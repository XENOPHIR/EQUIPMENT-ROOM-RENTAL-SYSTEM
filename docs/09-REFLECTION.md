# Reflection (Part G)

*Murad Babayev · M636i · Equipment and Room Rental System · 02.12.2026*

## 1. Requirement problems found late, and what they cost

One of the main lessons I learned from this project is that identifying problems early can save considerable time and effort. The defect log contains twelve issues: four related to requirements, four to design and four to implementation. Looking back, some of them could have been avoided with more careful analysis.

The most significant requirement issue was D-03. FR-25 allowed a resource to be checked out whenever its status was marked as AVAILABLE. However, this did not guarantee that the previous borrower had physically returned it. As a result, the same resource could potentially be assigned to two active loans.

I discovered this while working on transition T7 in the state machine, before implementation began. The correction was relatively straightforward: requirement version 1.1 introduced AC-25.3, an alternative flow was added to UC-06, and an open issue was recorded. Finding this problem early prevented a situation that could have caused real difficulties after release.

Other issues were related to unclear or inconsistent wording. FR-24, FR-26 and FR-27 did not clearly define whether the exact starting minute was included (D-01). The example in AC-26.1 also contradicted the 60-minute lead time in BR-01 (D-02). Additionally, NFR-03 referenced the wrong use case (D-12).

These problems showed me how important precise wording and consistency are. The first two were identified while reviewing acceptance criteria, whereas the incorrect reference remained unnoticed until the traceability matrix was generated.

Some problems came from missing scenarios rather than incorrect requirements. Time-based events, including expired reservations, no-shows and overdue loans, were not covered by a dedicated use case. UC-09 was eventually added, with Time acting as an actor.

Another gap appeared when I started the application with an empty database (D-07). Since registering a user required an existing Lab Manager session, there was initially no way to create the first user. This required an additional bootstrap path. It reminded me that the initial setup of a system is just as important as its regular workflows.

## 2. The change request

CR-01 introduced the option to extend a loan. At first, I expected this to be a small change involving a business rule, a service method and a new menu option.

However, inserting the option in the middle of the Lab Manager menu shifted the numbers of four existing commands. This meant that selecting an old menu number could trigger an entirely different operation (D-11). Regression tests ST-05 and ST-09 helped identify the problem.

The change affected seven documents and diagrams and required approximately ninety lines of code. Updating the documentation ultimately took more time than I expected.

This experience taught me not to underestimate small interface changes. Even a numbered console menu is part of the user experience, and changing it can affect existing behaviour. I also realised that impact analysis should consider documentation and tests, not just implementation.

## 3. Where the code left the design

During implementation, I had to adjust several design decisions to account for technical details that were not fully apparent during modelling.

One example was exception handling. The original design allowed the domain layer to raise `Refused`, an exception belonging to the service layer. To avoid an unwanted dependency, I replaced it with the domain-level `IllegalTransition` exception (D-06).

The original repository method `due()` also proved too generic for the required date conditions, so it was replaced with three more explicit methods (D-04).

Another issue occurred when processing damaged returns. SQLite does not allow a second `BEGIN` inside an already open transaction, so savepoints were introduced for the inner operation (D-05).

I also strengthened the audit log. Initially, its append-only behaviour relied on the application simply not providing a delete function. I later added database triggers to enforce this rule at the database level.

All these deviations are documented in section 8.4 of the design document (v1.2). This helped keep the final implementation consistent with the project documentation.

## 4. What I would do differently

If I were starting the project again, I would make several changes to my approach.

- Define exact time boundaries in the requirements from the beginning and check every example against the business rules.
- Include time-based events and the empty-database scenario in the use-case model during the initial analysis.
- Generate the test report and traceability matrix from the first test run to identify inconsistencies earlier.
- Add new console menu options at the end instead of changing the positions of existing commands.
- Estimate documentation updates separately when analysing change requests.

There are also practices I would keep. Maintaining the defect log from the beginning made it easier to track issues and understand the reasons behind decisions. Boundary-value testing proved useful by identifying D-08 during its first run. Running CI on a second operating system also helped uncover the unclosed database file issue on Windows (D-10).

Overall, the project helped me understand that software development involves much more than implementing features. Requirements, design, code, testing and documentation are closely connected, and a small oversight in one area can affect the rest of the system.

My biggest takeaway is the importance of questioning assumptions and checking how decisions work in practice. Several problems appeared only when I tested scenarios that I had not initially considered. Recognising and correcting them became an important part of the learning process and gave me a better understanding of how to approach future projects.
