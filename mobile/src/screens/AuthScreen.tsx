import React, { useState } from "react";
import { View, StyleSheet, Alert } from "react-native";
import { TextInput, Button, Text, SegmentedButtons } from "react-native-paper";
import * as SecureStore from "expo-secure-store";
import { loginApi, registerApi } from "../api/client";

export default function AuthScreen({ navigation }: { navigation: any }) {
  const [isLogin, setIsLogin] = useState(true);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [userType, setUserType] = useState("patient");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async () => {
    if (!email || !password) return Alert.alert("Error", "Fill all fields");
    setLoading(true);
    try {
      const result = isLogin
        ? await loginApi(email, password)
        : await registerApi(email, password, userType);
      await SecureStore.setItemAsync("access_token", result.access_token);
      await SecureStore.setItemAsync("refresh_token", result.refresh_token);
      await SecureStore.setItemAsync("user_type", result.user_type);
      navigation.reset({ index: 0, routes: [{ name: "Main" }] });
    } catch (err: any) {
      Alert.alert("Error", err?.response?.data?.error || "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <View style={styles.container}>
      <Text variant="headlineMedium" style={styles.title}>MedCore AI</Text>
      <Text variant="bodySmall" style={styles.subtitle}>Medical Intelligence Platform</Text>

      <SegmentedButtons
        value={isLogin ? "login" : "register"}
        onValueChange={(v) => setIsLogin(v === "login")}
        buttons={[
          { value: "login", label: "Login" },
          { value: "register", label: "Register" },
        ]}
        style={styles.segment}
      />

      <TextInput label="Email" value={email} onChangeText={setEmail} mode="outlined" keyboardType="email-address" autoCapitalize="none" style={styles.input} />
      <TextInput label="Password" value={password} onChangeText={setPassword} mode="outlined" secureTextEntry style={styles.input} />

      {!isLogin && (
        <SegmentedButtons
          value={userType}
          onValueChange={setUserType}
          buttons={[
            { value: "patient", label: "Patient" },
            { value: "doctor", label: "Doctor" },
            { value: "student", label: "Student" },
          ]}
          style={styles.segment}
        />
      )}

      <Button mode="contained" onPress={handleSubmit} loading={loading} disabled={loading} style={styles.button} buttonColor="#1B4F72">
        {isLogin ? "Login" : "Create Account"}
      </Button>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, justifyContent: "center", padding: 24, backgroundColor: "#F8FAFB" },
  title: { textAlign: "center", color: "#1B4F72", fontWeight: "bold" },
  subtitle: { textAlign: "center", color: "#666", marginBottom: 24 },
  segment: { marginBottom: 16 },
  input: { marginBottom: 12 },
  button: { marginTop: 8 },
});
