import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import * as api from "../api/client";

export function usePatient(patientId: string | null) {
  const queryClient = useQueryClient();

  const patient = useQuery({
    queryKey: ["patient", patientId],
    queryFn: () => api.getPatient(patientId!),
    enabled: !!patientId,
  });

  const updatePatient = useMutation({
    mutationFn: (data: Record<string, unknown>) => api.updatePatient(patientId!, data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["patient", patientId] }),
  });

  const addMedication = useMutation({
    mutationFn: (data: Record<string, unknown>) => api.addMedication(patientId!, data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["patient", patientId] }),
  });

  const removeMedication = useMutation({
    mutationFn: (medId: string) => api.removeMedication(patientId!, medId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["patient", patientId] }),
  });

  const addCondition = useMutation({
    mutationFn: (data: Record<string, unknown>) => api.addCondition(patientId!, data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["patient", patientId] }),
  });

  const addAllergy = useMutation({
    mutationFn: (data: Record<string, unknown>) => api.addAllergy(patientId!, data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["patient", patientId] }),
  });

  const addVitals = useMutation({
    mutationFn: (data: Record<string, unknown>) => api.addVitals(patientId!, data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["patient", patientId] }),
  });

  return { patient, updatePatient, addMedication, removeMedication, addCondition, addAllergy, addVitals };
}
