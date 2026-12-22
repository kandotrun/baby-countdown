import Foundation

/// 予定日に基づく妊娠経過の計算。
///
/// 基準: 予定日 - 280日（40週）を妊娠基準開始日とする。
/// baby.kan.run（Web版）と同じ計算ロジック。
public struct BabySchedule: Sendable, Equatable {
    public static let gestationDays = 280

    public var dueDate: Date

    public init(dueDate: Date) {
        self.dueDate = dueDate
    }

    /// JSTタイムゾーン（Asia/Tokyo、未解決時は UTC+9）
    public static var jstTimeZone: TimeZone {
        TimeZone(identifier: "Asia/Tokyo") ?? TimeZone(secondsFromGMT: 9 * 3600) ?? .current
    }

    /// JSTのグレゴリオ暦カレンダー
    public static var jstCalendar: Calendar {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = jstTimeZone
        return calendar
    }

    /// デフォルト予定日: 2027-03-08 (JST)。
    public static var defaultDueDate: Date {
        jstCalendar.date(from: DateComponents(year: 2027, month: 3, day: 8)) ?? .now
    }

    public enum Trimester: Sendable, Equatable {
        case first
        case second
        case third

        public var label: String {
            switch self {
            case .first: return "妊娠初期"
            case .second: return "妊娠中期"
            case .third: return "妊娠後期"
            }
        }
    }

    public enum TimelineMilestone: Sendable, Equatable {
        case firstTrimester
        case secondTrimester
        case thirdTrimester
        case birth
    }

    public struct Snapshot: Sendable, Equatable {
        /// 予定日（startOfDay）
        public let dueDay: Date
        /// 予定日までの残り日数（予定日超過は負）
        public let daysRemaining: Int
        /// 妊娠基準開始日からの経過日数
        public let elapsedDays: Int
        /// 妊娠週数（経過日数 / 7）
        public let weeks: Int
        /// 週内の日数
        public let weekRemainder: Int
        /// 「N週目」表示用の週番号（weeks + 1）
        public let gestationalWeek: Int
        /// 280日に対する進捗（0...1）
        public let progress: Double
        public let trimester: Trimester

        public var isDueToday: Bool { daysRemaining == 0 }
        public var isOverdue: Bool { daysRemaining < 0 }
        /// 妊娠基準開始日（予定日の280日前）より前か
        public var isPreGestation: Bool { daysRemaining > BabySchedule.gestationDays }
        /// 表示用の日数（予定日超過時も負号を出さず正の日数）
        public var displayDays: Int { abs(daysRemaining) }
        /// 表示用の日数単位（「日」または予定日超過時の「日目」）
        public var displayDaysUnit: String { isOverdue ? "日目" : "日" }
        /// 予定日のJST表示文字列（Web版と同じ "2027.3.8（月）" 形式、端末タイムゾーン・ロケール・暦法に依存しない）
        public var formattedDueDateJST: String {
            let components = BabySchedule.jstCalendar.dateComponents(
                [.year, .month, .day, .weekday],
                from: dueDay
            )
            guard
                let year = components.year,
                let month = components.month,
                let day = components.day,
                let weekday = components.weekday
            else {
                return ""
            }
            let weekdays = ["日", "月", "火", "水", "木", "金", "土"]
            let weekdayLabel = (1...7).contains(weekday) ? weekdays[weekday - 1] : ""
            return "\(year).\(month).\(day)（\(weekdayLabel)）"
        }
        /// Web版と一致する週数表示（基準開始前は "—"、予定日超過は "予定日すぎ"）
        public var weeksDisplayText: String {
            if isPreGestation {
                return "—"
            }
            if isOverdue {
                return "予定日すぎ"
            }
            return "\(weeks)週\(weekRemainder)日"
        }
        /// 週数の補助表示（「N週目」、基準開始前・予定日超過時は nil）
        public var gestationalWeekSubtext: String? {
            (isPreGestation || isOverdue) ? nil : "\(gestationalWeek)週目"
        }
        /// Web版と一致する経過日数表示（基準開始前は "—"）
        public var elapsedDisplayText: String {
            isPreGestation ? "—" : "\(elapsedDays)日目"
        }
        /// 経過日数の分母表示（"/ 280日"、基準開始前・予定日超過時は nil）
        public var elapsedSubtext: String? {
            (isPreGestation || isOverdue) ? nil : "/ \(BabySchedule.gestationDays)日"
        }
        /// Web版と一致する時期ラベル（基準開始前は "—"、予定日超過は "いつでもどうぞ"）
        public var periodDisplayText: String {
            if isPreGestation {
                return "—"
            }
            if isOverdue {
                return "いつでもどうぞ"
            }
            return trimester.label
        }
        /// ロック画面横長ウィジェットの要約行
        public var lockRectangularSummary: String {
            if isPreGestation {
                return "— ・ 開始前"
            }
            if isOverdue {
                return "予定日すぎ ・ いつでもどうぞ"
            }
            return "\(weeks)週\(weekRemainder)日 ・ \(trimester.label)"
        }
        /// タイムライン上でハイライトする現在の節（基準開始前のみ nil）
        public var activeMilestone: TimelineMilestone? {
            if isDueToday || isOverdue {
                return .birth
            }
            if isPreGestation {
                return nil
            }
            switch trimester {
            case .first: return .firstTrimester
            case .second: return .secondTrimester
            case .third: return .thirdTrimester
            }
        }
    }

    public func snapshot(at date: Date, calendar: Calendar) -> Snapshot {
        let today = calendar.startOfDay(for: date)
        let dueDay = calendar.startOfDay(for: dueDate)
        let baseline = calendar.date(byAdding: .day, value: -Self.gestationDays, to: dueDay) ?? dueDay

        let daysRemaining = calendar.dateComponents([.day], from: today, to: dueDay).day ?? 0
        let elapsedRaw = calendar.dateComponents([.day], from: baseline, to: today).day ?? 0
        let elapsedDays = max(elapsedRaw, 0)

        let weeks = elapsedDays / 7
        let weekRemainder = elapsedDays % 7
        let progress = min(max(Double(elapsedDays) / Double(Self.gestationDays), 0), 1)

        let trimester: Trimester
        if weeks < 14 {
            trimester = .first
        } else if weeks < 28 {
            trimester = .second
        } else {
            trimester = .third
        }

        return Snapshot(
            dueDay: dueDay,
            daysRemaining: daysRemaining,
            elapsedDays: elapsedDays,
            weeks: weeks,
            weekRemainder: weekRemainder,
            gestationalWeek: weeks + 1,
            progress: progress,
            trimester: trimester
        )
    }
}
