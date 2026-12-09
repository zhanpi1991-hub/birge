export const TASK_ICON: Record<string, string> = {
  sun: "☀️",
  moon: "🌙",
  food: "🍎",
  brush: "🪥",
  book: "📖",
  walk: "🚶",
  play: "🧩",
  home: "🏠",
  music: "🎵",
  hand: "👋",
  star: "⭐",
  bag: "🎒",
};
export const FEELING_ICON = { happy: "😊", calm: "😌", tired: "😴", worried: "😟", upset: "😢" } as const;
export const iconFor = (key: string | null | undefined) => (key && TASK_ICON[key]) || "⭐";
