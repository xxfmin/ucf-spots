import { NextResponse } from "next/server";
import moment from "moment-timezone";
import { FacilityStatus } from "@/types";
import { TIMEZONE, fetchBuildingData } from "@/lib/facilities";

// Force dynamic rendering (no caching)
export const dynamic = "force-dynamic";

/**
 * GET /api/facilities
 *
 * Query parameters:
 * - date: YYYY-MM-DD (optional, defaults to current date in ET)
 * - time: HH:mm:ss (optional, defaults to current time in ET)
 *
 * Returns: FacilityStatus JSON
 */
export async function GET(request: Request) {
  try {
    const url = new URL(request.url);
    const dateParam = url.searchParams.get("date");
    const timeParam = url.searchParams.get("time");

    // Determine the target moment
    let targetMoment: moment.Moment;

    if (dateParam && timeParam) {
      // Validate the date/time format
      const parsed = moment.tz(
        `${dateParam} ${timeParam}`,
        "YYYY-MM-DD HH:mm:ss",
        true,
        TIMEZONE
      );

      if (parsed.isValid()) {
        targetMoment = parsed;
      } else {
        console.warn(
          `Invalid date/time parameters: date=${dateParam}, time=${timeParam}. Using current time.`
        );
        targetMoment = moment().tz(TIMEZONE);
      }
    } else if (dateParam) {
      // Date provided but no time - use current time for that date
      const parsed = moment.tz(dateParam, "YYYY-MM-DD", true, TIMEZONE);
      if (parsed.isValid()) {
        const now = moment().tz(TIMEZONE);
        targetMoment = parsed
          .hour(now.hour())
          .minute(now.minute())
          .second(now.second());
      } else {
        targetMoment = moment().tz(TIMEZONE);
      }
    } else {
      // Default to current time in ET
      targetMoment = moment().tz(TIMEZONE);
    }

    // Fetch building data
    const facilities = await fetchBuildingData(targetMoment);

    // Build response
    const response: FacilityStatus = {
      timestamp: targetMoment.toISOString(),
      facilities,
    };

    return NextResponse.json(response);
  } catch (error) {
    console.error("Error in /api/facilities:", error);

    const errorMessage =
      error instanceof Error ? error.message : "Failed to fetch facilities";

    return NextResponse.json({ error: errorMessage }, { status: 500 });
  }
}
