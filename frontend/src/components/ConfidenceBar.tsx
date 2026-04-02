interface Props {
  confidence: number;
  level: "HIGH" | "MODERATE" | "LOW";
}

export default function ConfidenceBar({ confidence, level }: Props) {
  const pct = Math.round(confidence * 100);
  const color =
    pct >= 80 ? "bg-[#1E8449]" : pct >= 60 ? "bg-[#B7770D]" : "bg-[#C0392B]";
  const textColor =
    pct >= 80 ? "text-[#1E8449]" : pct >= 60 ? "text-[#B7770D]" : "text-[#C0392B]";

  return (
    <div className="flex items-center gap-2 mt-1">
      <div className="flex-1 h-2 bg-gray-200 rounded-full overflow-hidden">
        <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} />
      </div>
      <span className={`text-xs font-semibold ${textColor}`}>
        {level} ({pct}%)
      </span>
    </div>
  );
}
