import React from "react";
import { View, StyleSheet } from "react-native";
import { Text } from "react-native-paper";

interface Props {
  confidence: number;
  level: string;
}

export default function ConfidenceIndicator({ confidence, level }: Props) {
  const pct = Math.round(confidence * 100);
  const color = pct >= 80 ? "#1E8449" : pct >= 60 ? "#B7770D" : "#C0392B";

  return (
    <View style={styles.container}>
      <View style={styles.barBg}>
        <View style={[styles.barFill, { width: `${pct}%`, backgroundColor: color }]} />
      </View>
      <Text style={[styles.label, { color }]}>{level} {pct}%</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flexDirection: "row", alignItems: "center", gap: 6 },
  barBg: { width: 60, height: 4, backgroundColor: "#E5E7EB", borderRadius: 2, overflow: "hidden" },
  barFill: { height: "100%", borderRadius: 2 },
  label: { fontSize: 10, fontWeight: "600" },
});
