"""PRESENTATION LAYER: CONSOLE MENUS WITH RICH.

NO BUSINESS RULE HERE: READ INPUT, CALL ONE SERVICE METHOD, PRINT THE RESULT OR THE REFUSAL.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable
from datetime import date, datetime, time
from typing import TextIO

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from errs import __version__
from errs.clock import Clock, SystemClock
from errs.db import Database
from errs.domain import Condition, Reservation, ReservationStatus, Resource, ResourceStatus, ResourceType, Role
from errs.services import Refused, Services, Session

STATUS_STYLE = {
    "PENDING": "yellow", "APPROVED": "green", "CHECKED_OUT": "cyan", "OVERDUE": "bold red",
    "AVAILABLE": "green", "MAINTENANCE": "yellow", "RETIRED": "dim",
}


def parse_day(text: str, today: date) -> date:
    # "05.12.2026" OR "05.12" (THIS YEAR)
    parts = text.strip().split(".")
    if len(parts) == 2:
        parts.append(str(today.year))
    if len(parts) != 3:
        raise ValueError("date must look like 05.12.2026")
    return date(int(parts[2]), int(parts[1]), int(parts[0]))


def parse_clock(text: str) -> time:
    try:
        return datetime.strptime(text.strip(), "%H:%M").time()
    except ValueError:
        raise ValueError("time must look like 14:30") from None


def parse_end(text: str, day: date, today: date) -> datetime:
    # "16:00" = SAME DAY; "06.12 16:00" OR "06.12.2026 16:00" = ANOTHER DAY (EQUIPMENT LOANS)
    text = text.strip()
    if " " in text:
        other_day, clock = text.split(maxsplit=1)
        return datetime.combine(parse_day(other_day, today), parse_clock(clock))
    return datetime.combine(day, parse_clock(text))


def show(value) -> str:
    style = STATUS_STYLE.get(str(value))
    return f"[{style}]{value}[/]" if style else str(value)


class ConsoleApp:
    def __init__(self, services: Services, console: Console | None = None, stream: TextIO | None = None) -> None:
        self.s = services
        self.clock = services.clock
        self.console = console or Console()
        self.stream = stream                # SCRIPTED INPUT IN THE SYSTEM TESTS
        self.session: Session | None = None
        self.updater = services.updater

    # ------------------------------------------------------------------ INPUT / OUTPUT

    def ask(self, text: str, password: bool = False) -> str:
        if self.stream is not None:
            self.console.print(f"{text}: ", end="")
            line = self.stream.readline()
            if line == "":
                raise EOFError
            value = line.rstrip("\r\n")
            self.console.print("****" if password else value)        # NFR-05: NO PIN ON SCREEN
            return value.strip()
        return Prompt.ask(text, console=self.console, password=password).strip()

    def refused(self, error: Refused) -> None:
        for v in error.violations:
            self.console.print(f"[bold red]Refused[/] [red]{v.rule_id}[/]: {v.message}")

    def run_command(self, command: Callable[[], None]) -> None:
        """FR-31: TIME-BASED CHANGES FIRST, THEN THE COMMAND. A REFUSAL IS PRINTED, NOT RAISED."""
        try:
            self.updater.apply()
            command()
        except Refused as error:
            self.refused(error)
        except ValueError as error:
            self.console.print(f"[red]Input error:[/] {error}")

    # ------------------------------------------------------------------ MAIN LOOP

    def run(self) -> None:
        self.console.print(Panel.fit(f"[bold]Equipment and Room Rental System[/]  v{__version__}\n"
                                     "University lab desk", border_style="cyan"))
        try:
            if not self.s.auth.has_users():
                self.first_manager()
            while True:
                if self.session is None:
                    if not self.login_screen():
                        break
                elif self.session.role is Role.LAB_MANAGER:
                    self.menu(self.manager_items())
                else:
                    self.menu(self.borrower_items())
        except (EOFError, KeyboardInterrupt):
            self.console.print()
        self.console.print("Bye.")

    def first_manager(self) -> None:
        # A-08: USERS COME FROM THE LAB MANAGER, SO THE VERY FIRST ACCOUNT IS SET UP AT THE FIRST START
        self.console.print("[yellow]No users yet. Create the Lab Manager account.[/]")
        while True:
            try:
                self.s.auth.bootstrap_manager(self.ask("Lab Manager user ID"), self.ask("Full name"),
                                              self.ask("PIN (4-6 digits)", password=True))
                self.console.print("[green]Lab Manager created. Please log in.[/]")
                return
            except Refused as error:
                self.refused(error)

    def login_screen(self) -> bool:
        user_id = self.ask("User ID (q = quit)")
        if user_id.lower() == "q":
            return False
        try:
            self.session = self.s.auth.login(user_id, self.ask("PIN", password=True))
            self.console.print(f"[green]Logged in as {self.session.user_id} ({self.session.role}).[/]")
        except Refused as error:
            self.refused(error)
        return True

    def menu(self, items: list[tuple[str, Callable[[], None]]]) -> None:
        table = Table(show_header=False, box=None, padding=(0, 2))
        for key, (label, _) in enumerate(items, start=1):
            table.add_row(f"[cyan]{key}[/]", label)
        table.add_row("[cyan]0[/]", "Log out")
        self.console.print(Panel(table, title=f"{self.session.user_id} - {self.session.role}", border_style="cyan"))
        choice = self.ask("Choose")
        if choice == "0":
            self.session = None
            self.console.print("Logged out.")
        elif choice.isdigit() and 1 <= int(choice) <= len(items):
            self.run_command(items[int(choice) - 1][1])
        else:
            self.console.print("[red]Unknown choice.[/]")

    def borrower_items(self) -> list[tuple[str, Callable[[], None]]]:
        return [("Resources", self.list_resources), ("Schedule of a resource", self.schedule),
                ("New reservation", self.new_reservation), ("My reservations", self.my_reservations),
                ("Cancel a reservation", self.cancel)]

    def manager_items(self) -> list[tuple[str, Callable[[], None]]]:
        return [("Resources", self.list_resources), ("Schedule of a resource", self.schedule),
                ("Pending requests", self.pending), ("Check out", self.check_out),
                ("Record a return", self.record_return), ("Add a resource", self.add_resource),
                ("Change resource status", self.change_status), ("Register a user", self.register_user),
                ("Audit history", self.audit),
                # NEW ITEMS ONLY AT THE END: THE NUMBERS ARE PART OF THE INTERFACE (DEFECT FOUND WITH CR-01)
                ("Extend a loan", self.extend_loan)]

    # ------------------------------------------------------------------ COMMANDS FOR EVERYONE

    def list_resources(self) -> None:
        kind = self.ask("Type EQUIPMENT / ROOM (Enter = all)").upper() or None
        status = self.ask("Status AVAILABLE / MAINTENANCE / RETIRED (Enter = all)").upper() or None
        resources = self.s.catalog.list_resources(self.session, ResourceType(kind) if kind else None, None,
                                                  ResourceStatus(status) if status else None)
        table = Table(title="Resources")
        for col in ("ID", "Name", "Type", "Category", "Location", "Approval", "Min role", "Status"):
            table.add_column(col)
        for r in resources:
            table.add_row(r.resource_id, r.name, r.type, r.category, r.location,
                          "yes" if r.requires_approval else "no", r.min_role, show(r.status))
        self.console.print(table)

    def schedule(self) -> None:
        resource_id = self.ask("Resource ID").upper()
        day = parse_day(self.ask("Date (DD.MM.YYYY)"), self.clock.now().date())
        slots = self.s.catalog.schedule(self.session, resource_id, day)
        table = Table(title=f"{resource_id} on {day:%d.%m.%Y}")
        table.add_column("From")
        table.add_column("To")
        table.add_column("Who")
        for slot in slots:
            table.add_row(f"{slot.start:%d.%m %H:%M}", f"{slot.end:%d.%m %H:%M}", slot.label)
        self.console.print(table if slots else f"{resource_id} is free on {day:%d.%m.%Y}.")

    # ------------------------------------------------------------------ BORROWER COMMANDS

    def new_reservation(self) -> None:
        # NFR-03: 5 INPUTS - RESOURCE, DATE, START, END, CONFIRMATION
        today = self.clock.now().date()
        resource_id = self.ask("Resource ID").upper()
        day = parse_day(self.ask("Date (DD.MM.YYYY)"), today)
        start = datetime.combine(day, parse_clock(self.ask("Start (HH:MM)")))
        end = parse_end(self.ask("End (HH:MM, or DD.MM HH:MM for another day)"), day, today)
        if self.ask(f"Book {resource_id} {start:%d.%m %H:%M} - {end:%d.%m %H:%M}? (y/n)").lower() != "y":
            self.console.print("Not booked.")
            return
        r = self.s.reservations.request(self.session, resource_id, start, end)
        self.console.print(f"Reservation [bold]#{r.reservation_id}[/] is {show(r.status)}.")

    def my_reservations(self) -> None:
        self.console.print(self.reservation_table("My reservations",
                                                  self.s.reservations.my_reservations(self.session), owner=False))

    def cancel(self) -> None:
        r = self.s.reservations.cancel(self.session, self.ask_id("Reservation ID to cancel"))
        self.console.print(f"Reservation #{r.reservation_id} is {show(r.status)}.")

    # ------------------------------------------------------------------ LAB MANAGER COMMANDS

    def pending(self) -> None:
        waiting = self.s.reservations.pending(self.session)
        self.console.print(self.reservation_table("Pending requests (oldest start first)", waiting, owner=True))
        if not waiting:
            return
        answer = self.ask("Reservation ID to decide (Enter = back)")
        if not answer:
            return
        reservation_id = int(answer)
        decision = self.ask("Approve or reject? (a/r)").lower()
        if decision == "a":
            r = self.s.reservations.approve(self.session, reservation_id)
        elif decision == "r":
            r = self.s.reservations.reject(self.session, reservation_id, self.ask("Reason (at least 5 characters)"))
        else:
            raise ValueError("answer a or r")
        self.console.print(f"Reservation #{r.reservation_id} is {show(r.status)}.")

    def check_out(self) -> None:
        r = self.s.desk.check_out(self.session, self.ask_id("Reservation ID to hand out"))
        self.console.print(f"#{r.reservation_id} handed out, due back {r.end:%d.%m %H:%M}.")

    def record_return(self) -> None:
        reservation_id = self.ask_id("Reservation ID to take back")
        condition = Condition(self.ask("Condition OK / DAMAGED").upper())
        description = self.ask("What is damaged?") if condition is Condition.DAMAGED else None
        r = self.s.desk.record_return(self.session, reservation_id, condition, description)
        late = " [bold red]LATE[/]" if r.is_late() else ""
        self.console.print(f"#{r.reservation_id} {show(r.status)} ({condition}){late}.")

    def extend_loan(self) -> None:
        # UC-11 / FR-45 (CR-01)
        reservation_id = self.ask_id("Reservation ID of the loan")
        today = self.clock.now().date()
        new_end = parse_end(self.ask("New end (HH:MM today, or DD.MM HH:MM)"), today, today)
        r = self.s.desk.extend_loan(self.session, reservation_id, new_end)
        self.console.print(f"#{r.reservation_id} now due back {r.end:%d.%m %H:%M}.")

    def add_resource(self) -> None:
        resource = Resource(
            resource_id=self.ask("Resource ID").upper(),
            name=self.ask("Name"),
            type=ResourceType(self.ask("Type EQUIPMENT / ROOM").upper()),
            category=self.ask("Category"),
            location=self.ask("Location"),
            requires_approval=self.ask("Needs approval for students? (y/n)").lower() == "y",
            min_role=Role(self.ask("Minimum role STUDENT / STAFF").upper()),
        )
        self.s.catalog.add_resource(self.session, resource)
        self.console.print(f"{resource.resource_id} added as {show(resource.status)}.")

    def change_status(self) -> None:
        resource_id = self.ask("Resource ID").upper()
        status = ResourceStatus(self.ask("New status AVAILABLE / MAINTENANCE / RETIRED").upper())
        cancelled = self.s.catalog.change_status(self.session, resource_id, status)
        self.console.print(f"{resource_id} is {show(status)}; {cancelled} reservation(s) cancelled.")

    def register_user(self) -> None:
        user = self.s.auth.register_user(self.session, self.ask("New user ID").upper(), self.ask("Full name"),
                                         Role(self.ask("Role STUDENT / STAFF / LAB_MANAGER").upper()),
                                         self.ask("Initial PIN (4-6 digits)", password=True))
        self.console.print(f"User {user.user_id} ({user.role}) registered.")

    def audit(self) -> None:
        target = self.ask("Reservation number or resource ID").upper()
        if target.isdigit():
            entries = self.s.audit.history(self.session, reservation_id=int(target))
        else:
            entries = self.s.audit.history(self.session, resource_id=target)
        table = Table(title=f"History of {target}")
        for col in ("Time", "Actor", "Old", "New", "Note"):
            table.add_column(col)
        for e in entries:
            table.add_row(f"{e.at:%d.%m.%Y %H:%M}", e.actor, show(e.old_status or "-"), show(e.new_status),
                          e.note or "")
        self.console.print(table)

    # ------------------------------------------------------------------ HELPERS

    def ask_id(self, text: str) -> int:
        value = self.ask(text).lstrip("#")
        if not value.isdigit():
            raise ValueError("a reservation number is digits only")
        return int(value)

    def reservation_table(self, title: str, rows: list[Reservation], owner: bool) -> Table:
        table = Table(title=title)
        columns = ["#"] + (["User"] if owner else []) + ["Resource", "From", "To", "Status", "Note"]
        for col in columns:
            table.add_column(col)
        for r in rows:
            note = r.status_reason or ""
            if r.status is ReservationStatus.RETURNED and r.is_late():
                note = "returned late"
            cells = [str(r.reservation_id)] + ([r.user_id] if owner else [])
            cells += [r.resource_id, f"{r.start:%d.%m %H:%M}", f"{r.end:%d.%m %H:%M}", show(r.status), note]
            table.add_row(*cells)
        return table


# ---------------------------------------------------------------------- START


def seed_demo(services: Services) -> None:
    """DEMO DATA FOR A FIRST LOOK: 4 USERS, 5 RESOURCES (ONLY ON AN EMPTY DATABASE)."""
    services.auth.bootstrap_manager("M1", "Leyla Manager", "1111")
    manager = Session("M1", Role.LAB_MANAGER)
    for user_id, name, role, pin in [("S1", "Aysel Student", Role.STUDENT, "1234"),
                                     ("S2", "Kamran Student", Role.STUDENT, "2345"),
                                     ("T1", "Rauf Staff", Role.STAFF, "2222")]:
        services.auth.register_user(manager, user_id, name, role, pin)
    for resource in [
        Resource("CAM-01", "Canon EOS 250D", ResourceType.EQUIPMENT, "Camera", "Lab 3-12", True, Role.STUDENT),
        Resource("LAP-01", "Lenovo ThinkPad E14", ResourceType.EQUIPMENT, "Laptop", "Lab 3-12", False, Role.STUDENT),
        Resource("OSC-01", "Rigol DS1054Z", ResourceType.EQUIPMENT, "Oscilloscope", "Lab 3-14", True, Role.STAFF),
        Resource("R-204", "Study room 204", ResourceType.ROOM, "Study room", "Block 2", False, Role.STUDENT),
        Resource("LAB-3", "Electronics lab 3", ResourceType.ROOM, "Lab", "Block 3", True, Role.STUDENT),
    ]:
        services.catalog.add_resource(manager, resource)


def main(argv: list[str] | None = None, clock: Clock | None = None, stream: TextIO | None = None,
         console: Console | None = None) -> int:
    parser = argparse.ArgumentParser(prog="errs", description="Equipment and Room Rental System")
    parser.add_argument("--db", default=os.environ.get("ERRS_DB", "errs.db"),
                        help="SQLite file (default: errs.db or the ERRS_DB variable)")
    parser.add_argument("--seed-demo", action="store_true", help="fill an empty database with demo users and resources")
    parser.add_argument("--version", action="version", version=f"errs {__version__}")
    args = parser.parse_args(argv)

    db = Database(args.db)
    try:
        db.init_schema()
        services = Services.create(db, clock or SystemClock())
        console = console or Console()
        if args.seed_demo:
            if services.auth.has_users():
                console.print("[red]The database already has users; demo data is only added to an empty one.[/]")
                return 1
            seed_demo(services)
            console.print("Demo data added. Log in as M1 / 1111 (Lab Manager), S1 / 1234, S2 / 2345 (Students), "
                          "T1 / 2222 (Staff).")
            return 0
        ConsoleApp(services, console, stream).run()
        return 0
    finally:
        db.close()                              # ALSO ON WINDOWS: NO OPEN FILE LEFT BEHIND


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
