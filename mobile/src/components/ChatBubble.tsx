import React from "react";
import { View, StyleSheet } from "react-native";
import { Text } from "react-native-paper";
import ConfidenceIndicator from "./ConfidenceIndicator";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  confidence?: number;
  confidenceLevel?: string;
  domain?: string;
}

export default function ChatBubble({ message }: { message: Message }) {
  const isUser = message.role === "user";

  return (
    <View style={[styles.container, isUser ? styles.userContainer : styles.aiContainer]}>
      <View style={[styles.bubble, isUser ? styles.userBubble : styles.aiBubble]}>
        <Text style={[styles.text, isUser && styles.userText]}>{message.content}</Text>
        {!isUser && message.domain && (
          <View style={styles.meta}>
            <Text style={styles.domain}>{message.domain}</Text>
            {message.confidence != null && message.confidenceLevel && (
              <ConfidenceIndicator confidence={message.confidence} level={message.confidenceLevel} />
            )}
          </View>
        )}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { marginBottom: 12 },
  userContainer: { alignItems: "flex-end" },
  aiContainer: { alignItems: "flex-start" },
  bubble: { maxWidth: "80%", padding: 12, borderRadius: 16 },
  userBubble: { backgroundColor: "#2E86C1", borderBottomRightRadius: 4 },
  aiBubble: { backgroundColor: "#fff", borderBottomLeftRadius: 4, borderWidth: 1, borderColor: "#eee" },
  text: { fontSize: 14, lineHeight: 20, color: "#333" },
  userText: { color: "#fff" },
  meta: { marginTop: 8, flexDirection: "row", alignItems: "center", gap: 8 },
  domain: { fontSize: 11, backgroundColor: "#E8F0FE", color: "#1B4F72", paddingHorizontal: 6, paddingVertical: 2, borderRadius: 8, overflow: "hidden" },
});
