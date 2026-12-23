import XCTest
@testable import BabyCountdown

final class BabyScheduleTests: XCTestCase {
    private var calendar: Calendar {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = TimeZone(identifier: "Asia/Tokyo") ?? .current
        return calendar
    }

    private func date(
        _ year: Int,
        _ month: Int,
        _ day: Int,
        hour: Int = 0,
        minute: Int = 0,
        second: Int = 0
    ) -> Date {
        calendar.date(from: DateComponents(
            year: year,
            month: month,
            day: day,
            hour: hour,
            minute: minute,
            second: second
        ))!
    }

    func testWidgetTimelineRefreshesAtNextJSTMidnight() {
        let now = date(2026, 8, 3, hour: 21, minute: 30)
        let dates = WidgetTimelineSchedule.entryDates(
            startingAt: now,
            days: 7,
            calendar: calendar
        )

        XCTAssertEqual(dates.count, 8)
        XCTAssertEqual(dates[0], now)
        XCTAssertEqual(dates[1], date(2026, 8, 4, second: 1))
        XCTAssertEqual(dates[7], date(2026, 8, 10, second: 1))
    }

    func testDefaultDueDate() {
        let dueDate = BabySchedule.defaultDueDate
        XCTAssertEqual(calendar.component(.year, from: dueDate), 2027)
        XCTAssertEqual(calendar.component(.month, from: dueDate), 3)
        XCTAssertEqual(calendar.component(.day, from: dueDate), 8)
    }

    func testSnapshotMatchesWebVersionOn20260803() {
        // baby.kan.run と同じ日（2026-08-03）で同じ数値になること。
        let schedule = BabySchedule(dueDate: date(2027, 3, 8))
        let snapshot = schedule.snapshot(at: date(2026, 8, 3), calendar: calendar)

        XCTAssertEqual(snapshot.daysRemaining, 217)
        XCTAssertEqual(snapshot.elapsedDays, 63)
        XCTAssertEqual(snapshot.weeks, 9)
        XCTAssertEqual(snapshot.weekRemainder, 0)
        XCTAssertEqual(snapshot.gestationalWeek, 10)
        XCTAssertEqual(snapshot.trimester, .first)
        XCTAssertEqual(Int(snapshot.progress * 100), 22)
    }

    func testDueToday() {
        let schedule = BabySchedule(dueDate: date(2027, 3, 8))
        let snapshot = schedule.snapshot(at: date(2027, 3, 8), calendar: calendar)
        XCTAssertEqual(snapshot.daysRemaining, 0)
        XCTAssertTrue(snapshot.isDueToday)
        XCTAssertEqual(snapshot.progress, 1.0)
    }

    func testOverdue() {
        let schedule = BabySchedule(dueDate: date(2027, 3, 8))
        let snapshot = schedule.snapshot(at: date(2027, 3, 11), calendar: calendar)
        XCTAssertEqual(snapshot.daysRemaining, -3)
        XCTAssertTrue(snapshot.isOverdue)
        XCTAssertEqual(snapshot.progress, 1.0)
    }

    func testTrimesterBoundaries() {
        let schedule = BabySchedule(dueDate: date(2027, 3, 8))
        for (month, day, week, previous, next) in [
            (9, 7, 14, BabySchedule.Trimester.first, BabySchedule.Trimester.second),
            (12, 14, 28, .second, .third)
        ] {
            let midnight = date(2026, month, day)
            let before = schedule.snapshot(at: midnight.addingTimeInterval(-1), calendar: calendar)
            let after = schedule.snapshot(at: midnight, calendar: calendar)

            XCTAssertEqual(before.weeks, week - 1)
            XCTAssertEqual(before.weekRemainder, 6)
            XCTAssertEqual(before.trimester, previous)
            XCTAssertEqual(after.weeks, week)
            XCTAssertEqual(after.weekRemainder, 0)
            XCTAssertEqual(after.trimester, next)
        }
    }

    func testDisplayDaysAndUnitAvoidNegativeOverdueCount() {
        let schedule = BabySchedule(dueDate: date(2027, 3, 8))

        let beforeDue = schedule.snapshot(at: date(2026, 8, 3), calendar: calendar)
        XCTAssertEqual(beforeDue.displayDays, 217)
        XCTAssertEqual(beforeDue.displayDaysUnit, "日")

        let dueToday = schedule.snapshot(at: date(2027, 3, 8), calendar: calendar)
        XCTAssertEqual(dueToday.displayDays, 0)
        XCTAssertEqual(dueToday.displayDaysUnit, "日")

        let overdue = schedule.snapshot(at: date(2027, 3, 11), calendar: calendar)
        XCTAssertEqual(overdue.daysRemaining, -3)
        XCTAssertEqual(overdue.displayDays, 3)
        XCTAssertEqual(overdue.displayDaysUnit, "日目")
    }

    func testActiveMilestoneMatchesWebFromPreGestationThroughOverdue() {
        let schedule = BabySchedule(dueDate: date(2027, 3, 8))

        XCTAssertNil(schedule.snapshot(at: date(2026, 5, 31, hour: 23, minute: 59, second: 59), calendar: calendar).activeMilestone)
        XCTAssertEqual(schedule.snapshot(at: date(2026, 6, 1), calendar: calendar).activeMilestone, .firstTrimester)
        XCTAssertEqual(schedule.snapshot(at: date(2026, 9, 7), calendar: calendar).activeMilestone, .secondTrimester)
        XCTAssertEqual(schedule.snapshot(at: date(2026, 12, 14), calendar: calendar).activeMilestone, .thirdTrimester)
        XCTAssertEqual(schedule.snapshot(at: date(2027, 3, 7, hour: 23, minute: 59, second: 59), calendar: calendar).activeMilestone, .thirdTrimester)
        XCTAssertEqual(schedule.snapshot(at: date(2027, 3, 8), calendar: calendar).activeMilestone, .birth)
        XCTAssertEqual(schedule.snapshot(at: date(2027, 3, 11), calendar: calendar).activeMilestone, .birth)
    }

    func testFormattedDueDateJSTUsesGregorianJSTFormat() {
        let schedule = BabySchedule(dueDate: date(2027, 3, 8))
        let snapshot = schedule.snapshot(at: date(2026, 8, 3), calendar: calendar)
        XCTAssertEqual(snapshot.formattedDueDateJST, "2027.3.8（月）")

        let sundaySchedule = BabySchedule(dueDate: date(2027, 3, 7))
        let sundaySnapshot = sundaySchedule.snapshot(at: date(2026, 8, 3), calendar: calendar)
        XCTAssertEqual(sundaySnapshot.formattedDueDateJST, "2027.3.7（日）")
    }

    func testDisplayLabelsMatchWebAcrossPreGestationActiveDueAndOverdue() {
        let schedule = BabySchedule(dueDate: date(2027, 3, 8))

        let pre = schedule.snapshot(at: date(2026, 5, 31, hour: 23, minute: 59, second: 59), calendar: calendar)
        XCTAssertTrue(pre.isPreGestation)
        XCTAssertEqual(pre.weeksDisplayText, "—")
        XCTAssertNil(pre.gestationalWeekSubtext)
        XCTAssertEqual(pre.elapsedDisplayText, "—")
        XCTAssertNil(pre.elapsedSubtext)
        XCTAssertEqual(pre.periodDisplayText, "—")
        XCTAssertEqual(pre.lockRectangularSummary, "— ・ 開始前")

        let reference = schedule.snapshot(at: date(2026, 8, 3), calendar: calendar)
        XCTAssertFalse(reference.isPreGestation)
        XCTAssertEqual(reference.weeksDisplayText, "9週0日")
        XCTAssertEqual(reference.gestationalWeekSubtext, "10週目")
        XCTAssertEqual(reference.elapsedDisplayText, "63日目")
        XCTAssertEqual(reference.elapsedSubtext, "/ 280日")
        XCTAssertEqual(reference.periodDisplayText, "妊娠初期")
        XCTAssertEqual(reference.lockRectangularSummary, "9週0日 ・ 妊娠初期")

        let due = schedule.snapshot(at: date(2027, 3, 8), calendar: calendar)
        XCTAssertEqual(due.weeksDisplayText, "40週0日")
        XCTAssertEqual(due.gestationalWeekSubtext, "41週目")
        XCTAssertEqual(due.elapsedDisplayText, "280日目")
        XCTAssertEqual(due.elapsedSubtext, "/ 280日")
        XCTAssertEqual(due.periodDisplayText, "妊娠後期")

        let overdue = schedule.snapshot(at: date(2027, 3, 11), calendar: calendar)
        XCTAssertTrue(overdue.isOverdue)
        XCTAssertEqual(overdue.weeksDisplayText, "予定日すぎ")
        XCTAssertNil(overdue.gestationalWeekSubtext)
        XCTAssertEqual(overdue.elapsedDisplayText, "283日目")
        XCTAssertNil(overdue.elapsedSubtext)
        XCTAssertEqual(overdue.periodDisplayText, "いつでもどうぞ")
        XCTAssertEqual(overdue.lockRectangularSummary, "予定日すぎ ・ いつでもどうぞ")
    }
}
