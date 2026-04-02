import React, { useState } from "react";
import { View, ScrollView, StyleSheet, Alert } from "react-native";
import { TextInput, Button, Text, Card, Chip } from "react-native-paper";
import { createPatient } from "../api/client";

export default function ProfileScreen() {
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [dob, setDob] = useState("");
  const [sex, setSex] = useState("male");
  const [saved, setSaved] = useState(false);

  const handleSave = async () => {
    try {
      await createPatient({
        first_name: firstName,
        last_name: lastName,
        date_of_birth: dob || undefined,
        sex,
      });
      setSaved(true);
      Alert.alert("Success", "Profile saved");
    } catch (err: any) {
      Alert.alert("Error", err?.response?.data?.detail || "Failed to save");
    }
  };

  return (
    <ScrollView style={styles.container}>
      <Card style={styles.card}>
        <Card.Content>
          <Text variant="titleMedium" style={{ marginBottom: 12 }}>Demographics</Text>
          <TextInput label="First Name" value={firstName} onChangeText={setFirstName} mode="outlined" style={styles.input} />
          <TextInput label="Last Name" value={lastName} onChangeText={setLastName} mode="outlined" style={styles.input} />
          <TextInput label="Date of Birth (YYYY-MM-DD)" value={dob} onChangeText={setDob} mode="outlined" style={styles.input} />
          <View style={styles.chipRow}>
            {["male", "female", "other"].map((s) => (
              <Chip key={s} selected={sex === s} onPress={() => setSex(s)} style={styles.chip}>{s}</Chip>
            ))}
          </View>
          <Button mode="contained" onPress={handleSave} buttonColor="#1B4F72" style={styles.button}>
            Save Profile
          </Button>
        </Card.Content>
      </Card>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#F8FAFB", padding: 16 },
  card: { backgroundColor: "#fff", marginBottom: 16 },
  input: { marginBottom: 12, backgroundColor: "#fff" },
  chipRow: { flexDirection: "row", gap: 8, marginBottom: 16 },
  chip: { marginRight: 8 },
  button: { marginTop: 8 },
});
