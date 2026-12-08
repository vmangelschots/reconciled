from django.db import models
from django.db.models import Case, IntegerField, Sum, Value, When

from households.scoping import HouseholdManager, HouseholdOwned, HouseholdQuerySet, HouseholdScoped

# Tiers from most to least liquid; an account's tier follows its type.
# See the accounts spec's "Account tiers".
TIER_ORDER = ["everyday", "savings", "investments", "property", "loans"]
TYPE_TIERS = {
    "checking": "everyday",
    "cash": "everyday",
    "credit_card": "everyday",
    "other": "everyday",
    "savings": "savings",
    "investment": "investments",
    "property": "property",
    "loan": "loans",
}
# The budget accounts: their money is in pots, To assign or waiting for a
# category - see openspec/specs/envelopes, "Budget accounts".
BUDGET_TIERS = {"everyday", "savings"}
BUDGET_TYPES = [t for t, tier in TYPE_TIERS.items() if tier in BUDGET_TIERS]
# Types whose value is set by hand - see the value-adjustments spec.
VALUED_TYPES = {"investment", "property", "loan"}


def tier_position():
    """An expression for the position of an account's tier in TIER_ORDER,
    to order accounts by tier."""
    return Case(
        *[When(account_type=t, then=Value(TIER_ORDER.index(tier))) for t, tier in TYPE_TIERS.items()],
        default=Value(0),
        output_field=IntegerField(),
    )


class AccountQuerySet(HouseholdQuerySet):
    def visible(self):
        """The user's own accounts: everything except the off-bank account
        that holds covered entries. Every place that lists, offers or looks
        up an account for the user goes through this."""
        return self.filter(is_off_bank=False)


class Account(HouseholdOwned):
    class AccountType(models.TextChoices):
        CHECKING = "checking", "Checking"
        SAVINGS = "savings", "Savings"
        CREDIT_CARD = "credit_card", "Credit Card"
        CASH = "cash", "Cash"
        INVESTMENT = "investment", "Investment"
        PROPERTY = "property", "Property"
        LOAN = "loan", "Loan"
        OTHER = "other", "Other"

    name = models.CharField(max_length=255)
    account_type = models.CharField(max_length=20, choices=AccountType.choices)
    starting_balance_cents = models.BigIntegerField()
    archived = models.BooleanField(default=False)
    # Portfolio Performance cash accounts left out of this account's value:
    # see openspec/specs/portfolio-value-import.
    portfolio_excluded_cash = models.JSONField(default=list, blank=True)
    # The one account per household that holds covered entries (what a
    # tab's person paid for the user, see transactions/covered.py). It is
    # never listed, offered or totalled as an account: use visible().
    is_off_bank = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = HouseholdManager.from_queryset(AccountQuerySet)()

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["household"], condition=models.Q(is_off_bank=True), name="one_off_bank_account"
            )
        ]

    def __str__(self):
        return self.name

    @property
    def tier(self):
        return TYPE_TIERS[self.account_type]

    @property
    def is_budget_account(self):
        return self.tier in BUDGET_TIERS and not self.is_off_bank

    @property
    def current_balance_cents(self):
        """starting balance + sum of transactions, per the accounts spec."""
        # Parts of a split are inside their transaction's amount already.
        total = self.transactions.ledger_rows().aggregate(total=Sum("amount_cents"))["total"] or 0
        return self.starting_balance_cents + total


class Loan(HouseholdScoped):
    """A loan account's annuity terms. The schedule is computed from these,
    never stored; all rules live in transactions/loans.py. See
    openspec/specs/loan-schedules."""

    household_path = "account__household"

    account = models.OneToOneField(Account, on_delete=models.CASCADE, related_name="loan")
    principal_cents = models.BigIntegerField()
    # A percentage: 3.0000 is 3%.
    annual_rate = models.DecimalField(max_digits=7, decimal_places=4)
    term_months = models.PositiveIntegerField()
    first_payment_date = models.DateField()
    paid_from = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="loans_paid")
    payment_category = models.ForeignKey(
        "budgets.Category", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # Kept on edit, so a repost lines up on the same day.
    setup_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Loan for {self.account}"


class LoanCorrection(HouseholdScoped):
    """What the bank says is owed at the end of `date`. The schedule
    restarts from it at the next installment, with `payment_cents` or the
    annuity over the installments left; see transactions/loans.py and
    openspec/specs/loan-schedules."""

    household_path = "loan__account__household"

    loan = models.ForeignKey(Loan, on_delete=models.CASCADE, related_name="corrections")
    date = models.DateField()
    balance_cents = models.BigIntegerField()
    # The payment the bank takes from the next installment on; null means
    # the computed annuity.
    payment_cents = models.BigIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["date", "id"]
        constraints = [models.UniqueConstraint(fields=["loan", "date"], name="one_correction_per_date")]

    def __str__(self):
        return f"{self.loan} corrected on {self.date}"
