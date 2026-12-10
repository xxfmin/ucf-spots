import moment from "moment-timezone";
import HomeClient from "@/components/HomeClient";
import { DateTimeProvider } from "@/lib/DateTimeContext";
import { TIMEZONE, fetchBuildingData } from "@/lib/facilities";
import { FacilityStatus } from "@/types";

// Availability depends on the current time, so never prerender
export const dynamic = "force-dynamic";

export default async function Home() {
  const now = moment().tz(TIMEZONE);
  const timestamp = now.toISOString();

  let initialData: FacilityStatus | undefined;
  try {
    initialData = { timestamp, facilities: await fetchBuildingData(now) };
  } catch (error) {
    // Fall back to the client-side fetch, which shows its own error state
    console.error("Server prefetch of facilities failed:", error);
  }

  return (
    <DateTimeProvider initialDateTime={timestamp}>
      <HomeClient initialData={initialData} />
    </DateTimeProvider>
  );
}
