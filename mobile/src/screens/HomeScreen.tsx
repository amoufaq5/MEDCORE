import React from "react";
import { View, ScrollView, StyleSheet } from "react-native";
import { Card, Text, Button } from "react-native-paper";
import * as SecureStore from "expo-secure-store";

const actions = [
  { title: "Ask a Question", desc: "Chat with MedCore AI", screen: "Chat", icon: "chat" },
  { title: "My Profile", desc: "Manage your medical profile", screen: "Profile", icon: "account" },
];

export default function HomeScreen({ navigation }: { navigation: any }) {
  const handleLogout = async () => {
    await SecureStore.deleteItemAsync("access_token");
    await SecureStore.deleteItemAsync("refresh_token");
    navigation.reset({ index: 0, routes: [{ name: "Auth" }] });
  };

  return (
    <ScrollView style={styles.container}>
      <View style={styles.header}>
        <Text variant="headlineSmall" style={styles.title}>Welcome to MedCore AI</Text>
        <Button onPress={handleLogout} textColor="#666">Logout</Button>
      </View>
      {actions.map((a) => (
        <Card key={a.screen} style={styles.card} onPress={() => navigation.navigate(a.screen)}>
          <Card.Content>
            <Text variant="titleMedium" style={{ color: "#1B4F72" }}>{a.title}</Text>
            <Text variant="bodySmall" style={{ color: "#666", marginTop: 4 }}>{a.desc}</Text>
          </Card.Content>
        </Card>
      ))}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#F8FAFB", padding: 16 },
  header: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: 16 },
  title: { color: "#1B4F72", fontWeight: "bold" },
  card: { marginBottom: 12, backgroundColor: "#fff" },
});
