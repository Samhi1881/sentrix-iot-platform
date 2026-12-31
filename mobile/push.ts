import Constants from "expo-constants";
import * as Notifications from "expo-notifications";
import { Platform } from "react-native";

Notifications.setNotificationHandler({
  handleNotification: async () => ({ shouldShowBanner: true, shouldShowList: true,
    shouldPlaySound: true, shouldSetBadge: false }),
});

/** Needs a development build and an EAS project ID; does nothing otherwise. */
export async function registerForPush(call: (path: string, body?: unknown) => Promise<unknown>) {
  try {
    if (Platform.OS === "android") {
      await Notifications.setNotificationChannelAsync("default",
        { name: "Alerts", importance: Notifications.AndroidImportance.HIGH });
    }
    const { status } = await Notifications.requestPermissionsAsync();
    const projectId = Constants.expoConfig?.extra?.eas?.projectId;
    if (status !== "granted" || !projectId) return;
    const { data } = await Notifications.getExpoPushTokenAsync({ projectId });
    await call("/api/devices", { token: data });
  } catch (error) {
    console.warn("Push setup skipped", error);
  }
}
