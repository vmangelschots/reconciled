import json
from datetime import date
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from actualimport.importer import Importer, ImportRefused, check_boundary, euro
from actualimport.mapping import MappingError, read_mapping, suggest
from actualimport.reader import ExportError, read_export
from banksync.sync import household_lock
from households.context import household_context
from households.models import Household


class Command(BaseCommand):
    help = (
        "Import the history of an Actual Budget export into a household, once. Write a mapping with "
        "--write-mapping, edit it, try it with --mapping, and add --commit to keep the result."
    )

    def add_arguments(self, parser):
        parser.add_argument("export", help="The zip from Actual's Export data")
        parser.add_argument("--household", type=int, required=True)
        parser.add_argument(
            "--before", type=date.fromisoformat, required=True, help="Only import rows before this day (YYYY-MM-DD)"
        )
        mapping = parser.add_mutually_exclusive_group(required=True)
        mapping.add_argument("--write-mapping", metavar="FILE", help="Write a first version of the mapping to edit")
        mapping.add_argument("--mapping", metavar="FILE", help="The edited mapping")
        parser.add_argument("--commit", action="store_true", help="Keep the result; without it nothing is changed")
        parser.add_argument(
            "--allow-gaps", action="store_true", help="Commit although an account differs from Actual at the boundary"
        )
        parser.add_argument(
            "--allow-before",
            metavar="ID",
            type=int,
            action="append",
            default=[],
            help="A transaction before the boundary that may stay; repeat for more",
        )

    def handle(self, *args, **options):
        household = Household.objects.filter(pk=options["household"]).first()
        if household is None:
            raise CommandError("There's no household with that id.")
        try:
            export = read_export(options["export"], options["before"])
            with household_context(household):
                if options["write_mapping"]:
                    self._write_mapping(export, options["write_mapping"])
                else:
                    self._import(export, options)
        except (ExportError, MappingError, ImportRefused) as e:
            raise CommandError(f"{e}\nNothing was changed.") from e

    def _write_mapping(self, export, path):
        try:
            with open(path, "x", encoding="utf-8") as file:
                json.dump(suggest(export), file, indent=2, ensure_ascii=False)
        except OSError as e:
            raise CommandError(f"Can't write {path}: {e.strerror}.") from e
        self.stdout.write(f"Wrote {path}. Edit it, then run again with --mapping.")

    def _import(self, export, options):
        try:
            data = json.loads(Path(options["mapping"]).read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise CommandError(f"Can't read {options['mapping']}: {e}") from e
        # A bank sync or a restore must not write in between.
        with household_lock() as acquired:
            if not acquired:
                raise CommandError("A bank sync or restore is running. Try again when it's done.")
            with transaction.atomic():
                allowed = set(options["allow_before"])
                # First: after an import its new categories would fail the mapping.
                check_boundary(options["before"], allowed)
                importer = Importer(export, read_mapping(data, export), options["before"], allowed)
                report = importer.run()
                refused = options["commit"] and report.gaps and not options["allow_gaps"]
                if refused or not options["commit"]:
                    transaction.set_rollback(True)
        self._print(report, options["before"])
        if refused:
            raise CommandError("Some accounts have a gap. Look into them, or add --allow-gaps. Nothing was changed.")
        if options["commit"]:
            self.stdout.write(self.style.SUCCESS("Imported."))
        else:
            self.stdout.write("This was a dry run: nothing was changed. Add --commit to keep it.")

    def _print(self, report, before):
        self.stdout.write(f"Accounts, the day before {before}:")
        for a in report.accounts:
            start = "new" if a.old_start_cents is None else f"was {euro(a.old_start_cents)}"
            self.stdout.write(
                f"  {a.name} -> {a.target}: {euro(a.actual_cents)} in Actual,"
                f" starting balance {euro(a.new_start_cents)} ({start})"
            )
            if a.installments is not None:
                self.stdout.write(f"    Posted from its schedule instead, with {a.installments} payments matched")
            if a.gap_cents and a.valued:
                self.stdout.write(f"    Actual's value is out of date: an adjustment of {euro(a.gap_cents)} closes it")
            elif a.gap_cents:
                self.stdout.write(self.style.WARNING(f"    GAP: Reconciled had {euro(a.gap_cents)} more than Actual"))
        self._print_list("Skipped accounts", report.skipped_accounts)
        self.stdout.write("Rows in Actual:")
        for outcome, count in report.outcomes.most_common():
            self.stdout.write(f"  {count} {outcome}")
        self.stdout.write(f"New categories: {report.new_categories}, of which {report.new_pots} pots")
        if report.allowed:
            self.stdout.write(f"Kept rows before the boundary: {report.allowed}")
        for heading, lines in report.notes.items():
            self._print_list(heading, lines)

    def _print_list(self, heading, lines):
        if lines:
            self.stdout.write(f"{heading} ({len(lines)}):")
            for line in lines:
                self.stdout.write(f"  {line}")
