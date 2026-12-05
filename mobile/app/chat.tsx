import { ChatScreen } from "@/components/chat/ChatScreen";

/**
 * `/chat` (designs 02-15, 18-22). The picker reaches it with `router.replace`, so Android back here
 * leaves the app; the stored customer stays in AsyncStorage.
 */
export default function Chat() {
  return <ChatScreen />;
}
