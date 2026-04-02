import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { login, register } from "../api/client";
import type { UserType } from "../types";

interface FormData {
  email: string;
  password: string;
  user_type: UserType;
}

export default function Auth() {
  const [isLogin, setIsLogin] = useState(true);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();
  const { register: reg, handleSubmit, formState: { errors } } = useForm<FormData>({
    defaultValues: { email: "", password: "", user_type: "patient" },
  });

  const onSubmit = async (data: FormData) => {
    setError("");
    setLoading(true);
    try {
      const result = isLogin
        ? await login(data.email, data.password)
        : await register(data.email, data.password, data.user_type);
      localStorage.setItem("access_token", result.access_token);
      localStorage.setItem("refresh_token", result.refresh_token);
      localStorage.setItem("user_type", result.user_type);
      localStorage.setItem("user_id", result.user_id);
      navigate("/");
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: string } } })?.response?.data?.error || "Authentication failed";
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#F8FAFB]">
      <div className="w-full max-w-md bg-white rounded-2xl shadow-lg p-8">
        <h1 className="text-2xl font-bold text-[#1B4F72] text-center mb-2">MedCore AI</h1>
        <p className="text-sm text-gray-500 text-center mb-6">Medical Intelligence Platform</p>

        <div className="flex mb-6 bg-gray-100 rounded-lg p-1">
          <button onClick={() => setIsLogin(true)} className={`flex-1 py-2 text-sm font-medium rounded-md ${isLogin ? "bg-white shadow text-[#1B4F72]" : "text-gray-500"}`}>Login</button>
          <button onClick={() => setIsLogin(false)} className={`flex-1 py-2 text-sm font-medium rounded-md ${!isLogin ? "bg-white shadow text-[#1B4F72]" : "text-gray-500"}`}>Register</button>
        </div>

        {error && <div className="bg-red-50 text-[#C0392B] text-sm p-3 rounded-lg mb-4">{error}</div>}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Email</label>
            <input type="email" {...reg("email", { required: "Email required" })} className="w-full border rounded-lg px-3 py-2 text-sm" placeholder="you@example.com" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Password</label>
            <input type="password" {...reg("password", { required: "Password required", minLength: { value: 8, message: "Min 8 chars" } })} className="w-full border rounded-lg px-3 py-2 text-sm" placeholder="Min 8 characters" />
          </div>

          {!isLogin && (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">I am a</label>
              <select {...reg("user_type")} className="w-full border rounded-lg px-3 py-2 text-sm">
                <option value="patient">Patient</option>
                <option value="doctor">Doctor</option>
                <option value="student">Medical Student</option>
                <option value="researcher">Researcher</option>
                <option value="pharma">Pharma Professional</option>
                <option value="general">General User</option>
              </select>
            </div>
          )}

          <button type="submit" disabled={loading} className="w-full bg-[#1B4F72] text-white py-2.5 rounded-lg font-medium hover:bg-[#154360] disabled:opacity-50">
            {loading ? "Please wait..." : isLogin ? "Login" : "Create Account"}
          </button>
        </form>
      </div>
    </div>
  );
}
