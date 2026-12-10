import { createClient } from "@supabase/supabase-js";
import moment from "moment-timezone";
import {
  Facility,
  FacilityType,
  RoomStatus,
  AcademicRoom,
  ClassInfo,
} from "@/types";

// UCF timezone
export const TIMEZONE = "America/New_York";

// Minimum duration (in minutes) for a room to be considered "usefully available"
const MIN_USEFUL_MINUTES = 30;

// Minutes threshold for "opening soon" status
const OPENING_SOON_THRESHOLD = 20;

/**
 * Raw building data from Supabase RPC
 */
interface RawBuildingData {
  name: string;
  coordinates: {
    latitude: number;
    longitude: number;
  };
  hours: {
    open: string;
    close: string;
  };
  rooms: Record<
    string,
    {
      status: "available" | "occupied";
      passingPeriod?: boolean;
      currentClass?: ClassInfo | null;
      nextClass?: ClassInfo | null;
      availableAt?: string | null;
      availableFor?: number | null;
      availableUntil?: string | null;
    }
  >;
  isOpen: boolean;
  roomCounts: {
    available: number;
    total: number;
  };
}

/**
 * Checks if a room will be available soon (within threshold minutes)
 */
function isOpeningSoon(
  availableAt: string,
  targetMoment: moment.Moment
): boolean {
  // Parse the availableAt time (HH:mm:ss format)
  const availableTime = moment.tz(
    `${targetMoment.format("YYYY-MM-DD")} ${availableAt}`,
    "YYYY-MM-DD HH:mm:ss",
    TIMEZONE
  );

  // If the available time is before the target moment, it's already passed
  if (availableTime.isBefore(targetMoment)) {
    return false;
  }

  const diffInMinutes = availableTime.diff(targetMoment, "minutes");

  // Check if it's opening within the threshold (inclusive of 0)
  return diffInMinutes <= OPENING_SOON_THRESHOLD && diffInMinutes >= 0;
}

/**
 * Transforms raw Supabase data into the frontend Facility format
 */
function transformBuildingData(
  buildingId: string,
  buildingData: RawBuildingData,
  targetMoment: moment.Moment
): Facility {
  const facility: Facility = {
    id: buildingId,
    name: buildingData.name,
    type: FacilityType.ACADEMIC,
    coordinates: buildingData.coordinates,
    hours: buildingData.hours,
    isOpen: buildingData.isOpen,
    roomCounts: buildingData.roomCounts || { available: 0, total: 0 },
    rooms: {},
  };

  // Transform each room
  Object.entries(buildingData.rooms || {}).forEach(([roomNumber, roomData]) => {
    let status: RoomStatus;

    if (roomData.status === "available") {
      // Available room - check if it's just a passing period
      if (roomData.passingPeriod) {
        status = RoomStatus.PASSING_PERIOD;
      } else {
        status = RoomStatus.AVAILABLE;
      }
    } else {
      // Occupied room - check if it's opening soon
      if (
        roomData.availableAt &&
        isOpeningSoon(roomData.availableAt, targetMoment) &&
        roomData.availableFor &&
        roomData.availableFor >= MIN_USEFUL_MINUTES
      ) {
        status = RoomStatus.OPENING_SOON;
      } else {
        status = RoomStatus.OCCUPIED;
      }
    }

    const room: AcademicRoom = {
      status,
      currentClass: roomData.currentClass || undefined,
      nextClass: roomData.nextClass || undefined,
      passingPeriod: roomData.passingPeriod,
      availableAt: roomData.availableAt || undefined,
      availableFor:
        roomData.availableFor != null
          ? Math.max(0, roomData.availableFor)
          : undefined,
      availableUntil: roomData.availableUntil || undefined,
    };

    facility.rooms[roomNumber] = room;
  });

  return facility;
}

/**
 * Fetches building data from Supabase
 */
export async function fetchBuildingData(
  targetMoment: moment.Moment
): Promise<Record<string, Facility>> {
  const facilities: Record<string, Facility> = {};

  // Validate environment variables
  // Support both naming conventions
  const supabaseUrl =
    process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL;
  const supabaseKey =
    process.env.SUPABASE_KEY || process.env.SUPABASE_SERVICE_ROLE_KEY;

  if (!supabaseUrl || !supabaseKey) {
    throw new Error("Missing Supabase environment variables");
  }

  const supabase = createClient(supabaseUrl, supabaseKey);

  // Call the cached spots RPC function
  const { data, error } = await supabase.rpc("get_cached_spots", {
    check_time_param: targetMoment.format("HH:mm:ss"),
    check_date_param: targetMoment.format("YYYY-MM-DD"),
    min_minutes_param: MIN_USEFUL_MINUTES,
  });

  if (error) {
    console.error("Supabase RPC error:", error);
    throw new Error(`Database error: ${error.message}`);
  }

  // Transform each building
  if (data?.buildings) {
    Object.entries(data.buildings).forEach(([buildingId, buildingData]) => {
      facilities[buildingId] = transformBuildingData(
        buildingId,
        buildingData as RawBuildingData,
        targetMoment
      );
    });
  }

  return facilities;
}
