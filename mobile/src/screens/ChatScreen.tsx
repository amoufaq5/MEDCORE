import React, { useState, useRef } from "react";
import { View, FlatList, StyleSheet, KeyboardAvoidingView, Platform } from "react-native";
import { TextInput, IconButton, ActivityIndicator } from "react-native-paper";
import { useChat } from "../hooks/useChat";
import ChatBubble from "../components/ChatBubble";
import EmergencyBanner from "../components/EmergencyBanner";

export default function ChatScreen() {
  const [input, setInput] = useState("");
  const { messages, isLoading, send, reset } = useChat();
  const flatListRef = useRef<FlatList>(null);

  const handleSend = async () => {
    const trimmed = input.trim();
    if (!trimmed || isLoading) return;
    setInput("");
    await send(trimmed);
    setTimeout(() => flatListRef.current?.scrollToEnd({ animated: true }), 100);
  };

  const latestEscalation = messages.findLast((m) => m.escalationTriggered);

  return (
    <KeyboardAvoidingView style={styles.container} behavior={Platform.OS === "ios" ? "padding" : undefined} keyboardVerticalOffset={90}>
      {latestEscalation?.escalationMessage && (
        <EmergencyBanner message={latestEscalation.escalationMessage} />
      )}
      <FlatList
        ref={flatListRef}
        data={messages}
        keyExtractor={(m) => m.id}
        renderItem={({ item }) => <ChatBubble message={item} />}
        contentContainerStyle={styles.list}
        onContentSizeChange={() => flatListRef.current?.scrollToEnd({ animated: true })}
      />
      {isLoading && <ActivityIndicator style={styles.loader} color="#1B4F72" />}
      <View style={styles.inputRow}>
        <TextInput
          value={input}
          onChangeText={setInput}
          placeholder="Ask a medical question..."
          mode="outlined"
          style={styles.input}
          onSubmitEditing={handleSend}
          dense
        />
        <IconButton icon="send" iconColor="#1B4F72" onPress={handleSend} disabled={isLoading || !input.trim()} />
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#F8FAFB" },
  list: { padding: 16, paddingBottom: 8 },
  loader: { padding: 8 },
  inputRow: { flexDirection: "row", alignItems: "center", padding: 8, backgroundColor: "#fff", borderTopWidth: 1, borderTopColor: "#eee" },
  input: { flex: 1, backgroundColor: "#fff" },
});
