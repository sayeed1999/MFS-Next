import "../global.css";

import { Stack } from "expo-router";
import * as SplashScreen from "expo-splash-screen";
import { StatusBar } from "expo-status-bar";
import { useEffect, useState } from "react";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { loadSession } from "@/lib/session";

SplashScreen.preventAutoHideAsync().catch(() => {});

/** App shell: stack without native header, safe areas, light status bar on the pink headers. */
export default function RootLayout() {
  const [ready, setReady] = useState(false);

  useEffect(() => {
    // The stored customer and server address must be known before the first screen renders.
    loadSession().finally(() => {
      setReady(true);
      SplashScreen.hideAsync().catch(() => {});
    });
  }, []);

  if (!ready) return null;

  return (
    <SafeAreaProvider>
      <StatusBar style="light" />
      <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: "#FBF6F9" } }} />
    </SafeAreaProvider>
  );
}
