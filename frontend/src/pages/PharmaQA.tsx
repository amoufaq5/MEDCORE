import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import DocumentUpload from "../components/DocumentUpload";
import { analyzeDocument, getAnalyses } from "../api/client";
import type { AnalysisResponse, Finding } from "../types";

const DOC_TYPES = [
  { value: "cleaning_validation", label: "Cleaning Validation" },
  { value: "batch_record", label: "Batch Record" },
  { value: "hvac_qualification", label: "HVAC Qualification" },
  { value: "water_system_validation", label: "Water System Validation" },
  { value: "process_validation", label: "Process Validation" },
  { value: "stability_testing", label: "Stability Testing" },
];

const SEVERITY_COLORS: Record<string, string> = {
  critical: "bg-red-100 text-red-800",
  major: "bg-orange-100 text-orange-800",
  minor: "bg-yellow-100 text-yellow-800",
  info: "bg-blue-100 text-blue-800",
};

export default function PharmaQA() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [docType, setDocType] = useState("cleaning_validation");
  const [facilityName, setFacilityName] = useState("");
  const [result, setResult] = useState<AnalysisResponse | null>(null);

  const analyses = useQuery({ queryKey: ["analyses"], queryFn: getAnalyses });

  const analyze = useMutation({
    mutationFn: async () => {
      if (!file) throw new Error("No file");
      const fd = new FormData();
      fd.append("file", file);
      fd.append("document_type", docType);
      if (facilityName) fd.append("facility_name", facilityName);
      return analyzeDocument(fd);
    },
    onSuccess: (data) => {
      setResult(data);
      queryClient.invalidateQueries({ queryKey: ["analyses"] });
    },
  });

  const scoreColor = (s: number) => (s >= 80 ? "text-[#1E8449]" : s >= 60 ? "text-[#B7770D]" : "text-[#C0392B]");

  return (
    <div className="max-w-4xl mx-auto px-4 py-8">
      <div className="flex items-center gap-3 mb-6">
        <button onClick={() => navigate("/")} className="text-[#1B4F72] hover:underline text-sm">&larr; Home</button>
        <h1 className="text-2xl font-bold text-[#1B4F72]">Pharma QA</h1>
      </div>

      {/* Upload Section */}
      <div className="bg-white rounded-xl shadow-sm border p-6 mb-6">
        <h2 className="font-semibold text-lg mb-4">Analyze GMP Document</h2>
        <DocumentUpload onFileSelect={setFile} />
        <div className="grid md:grid-cols-2 gap-4 mt-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Document Type</label>
            <select value={docType} onChange={(e) => setDocType(e.target.value)} className="w-full border rounded-lg px-3 py-2 text-sm">
              {DOC_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Facility Name</label>
            <input value={facilityName} onChange={(e) => setFacilityName(e.target.value)} className="w-full border rounded-lg px-3 py-2 text-sm" placeholder="Optional" />
          </div>
        </div>
        <button
          onClick={() => analyze.mutate()}
          disabled={!file || analyze.isPending}
          className="mt-4 w-full bg-[#1B4F72] text-white py-2.5 rounded-lg font-medium hover:bg-[#154360] disabled:opacity-50"
        >
          {analyze.isPending ? "Analyzing..." : "Analyze Document"}
        </button>
        {analyze.error && <p className="text-[#C0392B] text-sm mt-2">{String(analyze.error)}</p>}
      </div>

      {/* Results */}
      {result && (
        <div className="bg-white rounded-xl shadow-sm border p-6 mb-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-semibold text-lg">Analysis Results</h2>
            <div className="text-center">
              <div className={`text-4xl font-bold ${scoreColor(result.compliance_score || 0)}`}>
                {result.compliance_score ?? "N/A"}%
              </div>
              <div className="text-xs text-gray-500">Compliance Score</div>
            </div>
          </div>
          <div className="flex gap-4 mb-4">
            <div className="bg-red-50 rounded-lg px-4 py-2 text-center">
              <div className="text-xl font-bold text-red-700">{result.critical_count}</div>
              <div className="text-xs text-red-600">Critical</div>
            </div>
            <div className="bg-orange-50 rounded-lg px-4 py-2 text-center">
              <div className="text-xl font-bold text-orange-700">{result.major_count}</div>
              <div className="text-xs text-orange-600">Major</div>
            </div>
            <div className="bg-yellow-50 rounded-lg px-4 py-2 text-center">
              <div className="text-xl font-bold text-yellow-700">{result.minor_count}</div>
              <div className="text-xs text-yellow-600">Minor</div>
            </div>
          </div>
          {result.findings.length > 0 && (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-gray-500">
                  <th className="py-2">Severity</th>
                  <th className="py-2">Finding</th>
                  <th className="py-2">Regulation</th>
                  <th className="py-2">Corrective Action</th>
                </tr>
              </thead>
              <tbody>
                {result.findings.map((f: Finding, i: number) => (
                  <tr key={i} className="border-b">
                    <td className="py-2"><span className={`px-2 py-0.5 rounded text-xs font-medium ${SEVERITY_COLORS[f.severity]}`}>{f.severity}</span></td>
                    <td className="py-2">{f.title}</td>
                    <td className="py-2 text-gray-500">{f.regulation}</td>
                    <td className="py-2 text-gray-600">{f.corrective_action}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {/* History */}
      {analyses.data && analyses.data.length > 0 && (
        <div className="bg-white rounded-xl shadow-sm border p-6">
          <h2 className="font-semibold text-lg mb-3">Analysis History</h2>
          <div className="space-y-2">
            {analyses.data.map((a) => (
              <div key={a.analysis_id} className="flex items-center justify-between bg-gray-50 rounded-lg px-4 py-2">
                <div>
                  <span className="font-medium text-sm">{a.filename}</span>
                  <span className="text-gray-400 text-xs ml-2">{a.document_type}</span>
                </div>
                <div className="flex items-center gap-3">
                  {a.compliance_score != null && (
                    <span className={`font-semibold text-sm ${scoreColor(a.compliance_score)}`}>{a.compliance_score}%</span>
                  )}
                  <span className="text-xs text-gray-400">{new Date(a.created_at).toLocaleDateString()}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
