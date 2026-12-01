"""SYSTEM TESTS - THE WHOLE PROGRAM THROUGH ITS CONSOLE: main() -> MENUS -> SERVICES -> SQLITE FILE.

INPUT IS A SCRIPT OF TYPED LINES, OUTPUT IS THE TEXT ON THE SCREEN. TECHNIQUE: USE-CASE SCENARIOS.
"""

import io
import shutil
import time

import pytest
from rich.console import Console

from errs.cli import main
from errs.clock import FixedClock

from helpers import at, verifies


@pytest.fixture(scope="session")
def demo_db(tmp_path_factory):
    # SEED ONCE (PBKDF2 IS SLOW ON PURPOSE), EVERY TEST GETS ITS OWN COPY
    path = tmp_path_factory.mktemp("demo") / "demo.db"
    assert main(["--db", str(path), "--seed-demo"], console=Console(file=io.StringIO())) == 0
    return path


@pytest.fixture
def db_file(demo_db, tmp_path):
    path = tmp_path / "errs.db"
    shutil.copy(demo_db, path)
    return path


def run(db_file, *lines, now="2026-12-01 10:00"):
    """TYPE THE LINES INTO THE PROGRAM, RETURN EVERYTHING IT PRINTED."""
    screen = io.StringIO()
    console = Console(file=screen, width=150, color_system=None)
    script = io.StringIO("\n".join(lines) + "\n")
    main(["--db", str(db_file)], clock=FixedClock(at(now)), stream=script, console=console)
    return screen.getvalue()


@verifies("FR-04", "FR-01", by="UC")
def test_st01_first_start_creates_the_lab_manager(tmp_path):
    """empty database: create M9 / "Nigar Manager" / PIN 9876, log in, log out, quit => manager menu shown"""
    out = run(tmp_path / "new.db", "M9", "Nigar Manager", "9876", "M9", "9876", "0", "q")
    assert "No users yet" in out and "Lab Manager created" in out
    assert "Logged in as M9 (LAB_MANAGER)" in out and "Pending requests" in out


@verifies("FR-04", "FR-05", by="UC")
def test_st02_demo_data_only_into_an_empty_database(db_file):
    """--seed-demo on the seeded copy => exit code 1; S1 / 1234 can log in and sees 5 resources"""
    assert main(["--db", str(db_file), "--seed-demo"], console=Console(file=io.StringIO())) == 1
    out = run(db_file, "S1", "1234", "1", "", "", "0", "q")
    for resource_id in ("CAM-01", "LAP-01", "OSC-01", "R-204", "LAB-3"):
        assert resource_id in out


@verifies("FR-09", "FR-17", "FR-20", "NFR-03", by="UC")
def test_st03_student_books_a_laptop_with_five_inputs(db_file):
    """S1: menu 3, LAP-01, 02.12.2026, 10:00, 12:00, y => "#1 is APPROVED" after exactly 5 inputs, listed in menu 4"""
    out = run(db_file, "S1", "1234", "3", "LAP-01", "02.12.2026", "10:00", "12:00", "y", "4", "0", "q")
    asked = out.split("Choose: 3")[1].split("Reservation #1")[0]
    inputs = [line for line in asked.splitlines() if ": " in line]
    assert len(inputs) == 5                                       # NFR-03
    assert "Reservation #1 is APPROVED" in out
    assert "02.12 10:00" in out.split("Choose: 4")[1]


@verifies("FR-18", "NFR-04", "FR-11", "FR-13", by="UC")
def test_st04_refusal_shows_every_rule_id_and_limit_on_screen(db_file):
    """S1 books room R-204 today 10:30-14:31 at 10:00 => "Refused BR-01 ... 60 min" and "Refused BR-04 ... 4 h" """
    out = run(db_file, "S1", "1234", "3", "R-204", "01.12.2026", "10:30", "14:31", "y", "0", "q")
    assert "Refused BR-01" in out and "60 min" in out
    assert "Refused BR-04" in out and "4 h" in out
    assert "Reservation #" not in out


@verifies("FR-17", "FR-22", "FR-23", "FR-25", "FR-28", "FR-29", "FR-30", "FR-33", by="UC")
def test_st05_whole_lending_cycle_at_the_lab_desk(db_file):
    """S1 asks for CAM-01 (PENDING); M1 approves, hands out 11:50, takes back DAMAGED => history of #1 shows all"""
    out = run(db_file, "S1", "1234", "3", "CAM-01", "01.12.2026", "12:00", "14:00", "y", "0", "q")
    assert "Reservation #1 is PENDING" in out
    run(db_file, "M1", "1111", "3", "1", "a", "0", "q")
    out = run(db_file, "M1", "1111", "4", "1", "5", "1", "DAMAGED", "lens cracked", "9", "1", "0", "q",
              now="2026-12-01 11:50")
    assert "#1 handed out, due back 01.12 14:00" in out
    assert "#1 RETURNED (DAMAGED)" in out
    history = out.split("History of 1")[1]
    for step in ("PENDING", "APPROVED", "CHECKED_OUT", "RETURNED"):
        assert step in history
    out = run(db_file, "S1", "1234", "1", "", "MAINTENANCE", "0", "q", now="2026-12-01 12:00")
    assert "CAM-01" in out.split("Choose: 1")[1]                   # FR-29: NOW IN MAINTENANCE


@verifies("FR-08", "NFR-07", by="UC")
def test_st06_other_students_see_only_busy(db_file):
    """S1 books LAP-01 02.12 10-12; S2 opens the schedule of LAP-01 for 02.12 => "Busy", no "S1" """
    run(db_file, "S1", "1234", "3", "LAP-01", "02.12.2026", "10:00", "12:00", "y", "0", "q")
    out = run(db_file, "S2", "2345", "2", "LAP-01", "02.12.2026", "0", "q")
    table = out.split("LAP-01 on 02.12.2026")[1]
    assert "Busy" in table and "S1" not in table and "Aysel" not in table


@verifies("FR-02", "BR-09", by="UC")
def test_st07_three_wrong_pins_lock_the_account(db_file):
    """S1 types 0000 three times, then the right PIN at 10:03 => three refusals and "locked until 10:05" """
    out = run(db_file, "S1", "0000", "S1", "0000", "S1", "0000", "q", now="2026-12-01 10:00")
    assert out.count("invalid user ID or PIN") == 3
    out = run(db_file, "S1", "1234", "q", now="2026-12-01 10:03")
    assert "locked until 10:05" in out


@verifies("FR-31", "FR-24", by="UC")
def test_st08_first_command_after_a_restart_applies_the_time_rules(db_file):
    """S1 asks for CAM-01 at 12:00 (PENDING); program started again at 13:00, S1 opens menu 4 => EXPIRED (AC-31.1)"""
    run(db_file, "S1", "1234", "3", "CAM-01", "01.12.2026", "12:00", "13:00", "y", "0", "q")
    out = run(db_file, "S1", "1234", "4", "0", "q", now="2026-12-01 13:00")
    assert "EXPIRED" in out.split("Choose: 4")[1]


@verifies("NFR-05", by="INSPECT")
def test_st09_pin_never_appears_on_the_screen(db_file):
    """log in with PIN 1234, register T9 with PIN 482913 => neither PIN printed, "****" printed instead"""
    out = run(db_file, "M1", "1111", "8", "T9", "New Staff", "STAFF", "482913", "0", "q")
    assert "1111" not in out and "482913" not in out and "****" in out
    assert "User T9 (STAFF) registered" in out


@verifies("NFR-02", by="PERF")
def test_st10_login_prompt_appears_within_2_seconds(db_file):
    """start the program and quit at once => first prompt printed in under 2 s"""
    began = time.perf_counter()
    out = run(db_file, "q")
    assert "User ID (q = quit)" in out
    assert time.perf_counter() - began < 2.0


@verifies("FR-03", by="UC")
def test_st11_each_role_sees_only_its_own_menu(db_file):
    """S1 and M1 log in => student menu has no "Check out"; manager menu has no "New reservation" """
    student = run(db_file, "S1", "1234", "0", "q")
    manager = run(db_file, "M1", "1111", "0", "q")
    assert "New reservation" in student and "Check out" not in student and "Audit history" not in student
    assert "Check out" in manager and "New reservation" not in manager


def test_st12_typing_errors_do_not_stop_the_program(db_file):
    """S1: menu 3 with date "32.13.2026", then menu 9, then menu 4 => input error, unknown choice, still running"""
    out = run(db_file, "S1", "1234", "3", "LAP-01", "32.13.2026", "9", "4", "0", "q")
    assert "Input error" in out and "Unknown choice" in out and "My reservations" in out and "Bye." in out


@verifies("FR-45", "FR-32", by="UC")
def test_st13_lab_manager_extends_a_loan_at_the_desk(db_file):
    """S1 books LAP-01 11-12, M1 hands it out at 11:00, extends it to 14:00 (menu 10) => due 14:00, note in history"""
    run(db_file, "S1", "1234", "3", "LAP-01", "01.12.2026", "11:00", "12:00", "y", "0", "q")
    out = run(db_file, "M1", "1111", "4", "1", "10", "1", "14:00", "9", "1", "0", "q", now="2026-12-01 11:00")
    assert "#1 now due back 01.12 14:00" in out
    assert "end 01.12 12:00 -> 01.12 14:00" in out.split("History of 1")[1]
