interface Props {
  message: string;
  type?: string;
}

export default function EscalationAlert({ message, type }: Props) {
  return (
    <div className="bg-red-50 border-2 border-[#C0392B] rounded-lg p-4 my-2 animate-pulse">
      <div className="flex items-start gap-3">
        <span className="text-2xl">🚨</span>
        <div className="flex-1">
          <h4 className="font-bold text-[#C0392B] text-sm uppercase">
            {type ? `Emergency: ${type.replace(/_/g, " ")}` : "Emergency Alert"}
          </h4>
          <p className="text-[#C0392B] font-semibold mt-1">{message}</p>
          <a
            href="tel:911"
            className="inline-block mt-3 bg-[#C0392B] text-white px-4 py-2 rounded-lg font-bold text-sm hover:bg-red-700"
          >
            Call Emergency Services (911)
          </a>
        </div>
      </div>
    </div>
  );
}
