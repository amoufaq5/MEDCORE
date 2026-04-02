import { useForm } from "react-hook-form";

interface PatientFormData {
  first_name: string;
  last_name: string;
  date_of_birth: string;
  sex: string;
  weight_kg: number | "";
  height_cm: number | "";
  blood_type: string;
  phone: string;
  address: string;
}

interface Props {
  defaultValues?: Partial<PatientFormData>;
  onSubmit: (data: PatientFormData) => void;
  isLoading?: boolean;
}

export default function PatientProfileForm({ defaultValues, onSubmit, isLoading }: Props) {
  const { register, handleSubmit } = useForm<PatientFormData>({
    defaultValues: { first_name: "", last_name: "", date_of_birth: "", sex: "", weight_kg: "", height_cm: "", blood_type: "", phone: "", address: "", ...defaultValues },
  });

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">First Name</label>
          <input {...register("first_name")} className="w-full border rounded-lg px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Last Name</label>
          <input {...register("last_name")} className="w-full border rounded-lg px-3 py-2 text-sm" />
        </div>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Date of Birth</label>
          <input type="date" {...register("date_of_birth")} className="w-full border rounded-lg px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Sex</label>
          <select {...register("sex")} className="w-full border rounded-lg px-3 py-2 text-sm">
            <option value="">Select</option>
            <option value="male">Male</option>
            <option value="female">Female</option>
            <option value="other">Other</option>
          </select>
        </div>
      </div>
      <div className="grid grid-cols-3 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Weight (kg)</label>
          <input type="number" step="0.1" {...register("weight_kg")} className="w-full border rounded-lg px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Height (cm)</label>
          <input type="number" step="0.1" {...register("height_cm")} className="w-full border rounded-lg px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Blood Type</label>
          <select {...register("blood_type")} className="w-full border rounded-lg px-3 py-2 text-sm">
            <option value="">Select</option>
            {["A+","A-","B+","B-","AB+","AB-","O+","O-"].map(t => <option key={t} value={t}>{t}</option>)}
          </select>
        </div>
      </div>
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">Phone</label>
        <input {...register("phone")} className="w-full border rounded-lg px-3 py-2 text-sm" />
      </div>
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">Address</label>
        <input {...register("address")} className="w-full border rounded-lg px-3 py-2 text-sm" />
      </div>
      <button type="submit" disabled={isLoading} className="w-full bg-[#1B4F72] text-white py-2 rounded-lg font-medium hover:bg-[#154360] disabled:opacity-50">
        {isLoading ? "Saving..." : "Save Profile"}
      </button>
    </form>
  );
}
