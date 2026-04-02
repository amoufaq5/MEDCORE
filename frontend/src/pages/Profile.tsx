import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { usePatient } from "../hooks/usePatient";
import PatientProfileForm from "../components/PatientProfileForm";
import { createPatient, getFhir } from "../api/client";

export default function Profile() {
  const navigate = useNavigate();
  const [patientId, setPatientId] = useState<string | null>(localStorage.getItem("patient_id"));
  const { patient, addMedication, removeMedication, addCondition, addAllergy, addVitals, updatePatient } = usePatient(patientId);
  const [medName, setMedName] = useState("");
  const [condName, setCondName] = useState("");
  const [allergen, setAllergen] = useState("");

  const handleCreateProfile = async (data: Record<string, unknown>) => {
    try {
      const result = await createPatient(data);
      localStorage.setItem("patient_id", result.id);
      setPatientId(result.id);
    } catch { /* ignore */ }
  };

  const handleExportFhir = async () => {
    if (!patientId) return;
    try {
      const fhir = await getFhir(patientId);
      const blob = new Blob([JSON.stringify(fhir, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `patient-${patientId}-fhir.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch { /* ignore */ }
  };

  const p = patient.data;

  return (
    <div className="max-w-3xl mx-auto px-4 py-8">
      <div className="flex items-center gap-3 mb-6">
        <button onClick={() => navigate("/")} className="text-[#1B4F72] hover:underline text-sm">&larr; Home</button>
        <h1 className="text-2xl font-bold text-[#1B4F72]">Patient Profile</h1>
      </div>

      {!patientId ? (
        <div className="bg-white rounded-xl shadow-sm border p-6">
          <h2 className="font-semibold text-lg mb-4">Create Your Profile</h2>
          <PatientProfileForm onSubmit={handleCreateProfile} />
        </div>
      ) : patient.isLoading ? (
        <p className="text-gray-500">Loading...</p>
      ) : p ? (
        <div className="space-y-6">
          {/* Demographics */}
          <div className="bg-white rounded-xl shadow-sm border p-6">
            <h2 className="font-semibold text-lg mb-4">Demographics</h2>
            <PatientProfileForm
              defaultValues={{ first_name: p.first_name || "", last_name: p.last_name || "", date_of_birth: p.date_of_birth || "", sex: p.sex || "" }}
              onSubmit={(data) => updatePatient.mutate(data)}
              isLoading={updatePatient.isPending}
            />
          </div>

          {/* Medications */}
          <div className="bg-white rounded-xl shadow-sm border p-6">
            <h2 className="font-semibold text-lg mb-3">Medications</h2>
            <div className="space-y-2 mb-3">
              {p.medications.map((m) => (
                <div key={m.id} className="flex items-center justify-between bg-gray-50 rounded-lg px-3 py-2">
                  <div>
                    <span className="font-medium text-sm">{m.name}</span>
                    {m.dosage && <span className="text-gray-500 text-xs ml-2">{m.dosage}</span>}
                  </div>
                  <button onClick={() => removeMedication.mutate(m.id)} className="text-[#C0392B] text-xs hover:underline">Remove</button>
                </div>
              ))}
            </div>
            <div className="flex gap-2">
              <input value={medName} onChange={(e) => setMedName(e.target.value)} placeholder="Medication name" className="flex-1 border rounded-lg px-3 py-2 text-sm" />
              <button onClick={() => { if (medName) { addMedication.mutate({ medication_name: medName }); setMedName(""); } }} className="bg-[#2E86C1] text-white px-3 py-2 rounded-lg text-sm">Add</button>
            </div>
          </div>

          {/* Conditions */}
          <div className="bg-white rounded-xl shadow-sm border p-6">
            <h2 className="font-semibold text-lg mb-3">Conditions</h2>
            <div className="space-y-2 mb-3">
              {p.conditions.map((c) => (
                <div key={c.id} className="bg-gray-50 rounded-lg px-3 py-2 text-sm">
                  <span className="font-medium">{c.name}</span>
                  {c.icd10 && <span className="text-gray-400 text-xs ml-2">{c.icd10}</span>}
                </div>
              ))}
            </div>
            <div className="flex gap-2">
              <input value={condName} onChange={(e) => setCondName(e.target.value)} placeholder="Condition name" className="flex-1 border rounded-lg px-3 py-2 text-sm" />
              <button onClick={() => { if (condName) { addCondition.mutate({ condition_name: condName }); setCondName(""); } }} className="bg-[#2E86C1] text-white px-3 py-2 rounded-lg text-sm">Add</button>
            </div>
          </div>

          {/* Allergies */}
          <div className="bg-white rounded-xl shadow-sm border p-6">
            <h2 className="font-semibold text-lg mb-3">Allergies</h2>
            <div className="space-y-2 mb-3">
              {p.allergies.map((a) => (
                <div key={a.id} className="bg-gray-50 rounded-lg px-3 py-2 text-sm">
                  <span className="font-medium">{a.allergen}</span>
                  <span className={`text-xs ml-2 px-1.5 py-0.5 rounded ${a.severity === "severe" || a.severity === "life_threatening" ? "bg-red-100 text-red-700" : "bg-yellow-100 text-yellow-700"}`}>{a.severity}</span>
                </div>
              ))}
            </div>
            <div className="flex gap-2">
              <input value={allergen} onChange={(e) => setAllergen(e.target.value)} placeholder="Allergen" className="flex-1 border rounded-lg px-3 py-2 text-sm" />
              <button onClick={() => { if (allergen) { addAllergy.mutate({ allergen }); setAllergen(""); } }} className="bg-[#2E86C1] text-white px-3 py-2 rounded-lg text-sm">Add</button>
            </div>
          </div>

          {/* FHIR Export */}
          <button onClick={handleExportFhir} className="w-full bg-[#1E8449] text-white py-2.5 rounded-lg font-medium hover:bg-green-700">
            Export as FHIR R4 JSON
          </button>
        </div>
      ) : null}
    </div>
  );
}
