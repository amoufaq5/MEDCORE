import { useNavigate } from "react-router-dom";

const actions = [
  { title: "Ask a Question", desc: "Chat with MedCore AI about symptoms, drugs, or conditions", path: "/chat", icon: "💬" },
  { title: "My Profile", desc: "Manage your medical profile, medications, and allergies", path: "/profile", icon: "👤" },
  { title: "Pharma QA", desc: "Analyze GMP documents for compliance", path: "/pharma", icon: "📋" },
];

export default function Home() {
  const navigate = useNavigate();
  const userType = localStorage.getItem("user_type") || "patient";

  const handleLogout = () => {
    localStorage.clear();
    navigate("/auth");
  };

  return (
    <div className="max-w-4xl mx-auto px-4 py-8">
      <div className="flex justify-between items-center mb-8">
        <div>
          <h1 className="text-3xl font-bold text-[#1B4F72]">MedCore AI</h1>
          <p className="text-sm text-gray-500 mt-1">Medical Intelligence Platform</p>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-sm bg-[#2E86C1] text-white px-3 py-1 rounded-full">{userType}</span>
          <button onClick={handleLogout} className="text-sm text-gray-500 hover:text-gray-700">Logout</button>
        </div>
      </div>

      <div className="grid md:grid-cols-3 gap-4">
        {actions.map((a) => (
          <button
            key={a.path}
            onClick={() => navigate(a.path)}
            className="bg-white rounded-xl shadow-sm border border-gray-100 p-6 text-left hover:shadow-md transition-shadow"
          >
            <span className="text-3xl">{a.icon}</span>
            <h3 className="font-semibold text-[#1B4F72] mt-3">{a.title}</h3>
            <p className="text-sm text-gray-500 mt-1">{a.desc}</p>
          </button>
        ))}
      </div>
    </div>
  );
}
