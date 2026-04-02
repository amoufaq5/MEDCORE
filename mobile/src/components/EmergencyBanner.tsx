import React from "react";
import { View, StyleSheet, Linking } from "react-native";
import { Text, Button } from "react-native-paper";

interface Props {
  message: string;
}

export default function EmergencyBanner({ message }: Props) {
  return (
    <View style={styles.container}>
      <Text style={styles.title}>EMERGENCY ALERT</Text>
      <Text style={styles.message}>{message}</Text>
      <Button
        mode="contained"
        onPress={() => Linking.openURL("tel:911")}
        buttonColor="#fff"
        textColor="#C0392B"
        style={styles.button}
      >
        Call 911
      </Button>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { backgroundColor: "#C0392B", padding: 16, margin: 8, borderRadius: 12 },
  title: { color: "#fff", fontWeight: "bold", fontSize: 14, marginBottom: 4 },
  message: { color: "#fff", fontSize: 13, marginBottom: 12, lineHeight: 18 },
  button: { alignSelf: "flex-start" },
});
