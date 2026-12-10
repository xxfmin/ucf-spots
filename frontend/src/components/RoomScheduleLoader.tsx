"use client";

import { useQuery } from "@tanstack/react-query";
import { RoomScheduleBlock } from "@/types";
import StatusBarTimeline from "./StatusBarTimeline";
import { useDateTimeContext } from "@/lib/DateTimeContext";

interface RoomScheduleLoaderProps {
  buildingId: string;
  roomNumber: string;
  buildingHours: {
    open: string;
    close: string;
  };
}

async function fetchRoomSchedule(
  buildingId: string,
  roomNumber: string,
  date: string,
  time: string
): Promise<RoomScheduleBlock[]> {
  const params = new URLSearchParams({
    buildingId,
    roomNumber,
    date,
    time,
  });

  const response = await fetch(`/api/room-schedule?${params}`);

  if (!response.ok) {
    throw new Error("Failed to fetch room schedule");
  }

  return response.json();
}

export default function RoomScheduleLoader({
  buildingId,
  roomNumber,
  buildingHours,
}: RoomScheduleLoaderProps) {
  const { formattedDate, formattedTime } = useDateTimeContext();

  const { data, isLoading, error } = useQuery({
    queryKey: ["room-schedule", buildingId, roomNumber, formattedDate, formattedTime],
    queryFn: () => fetchRoomSchedule(buildingId, roomNumber, formattedDate, formattedTime),
    staleTime: 60 * 1000, // Cache for 1 minute
    retry: 1,
  });

  if (isLoading) {
    return (
      <div className="w-full">
        <div className="flex h-8 gap-0.5 motion-safe:animate-pulse">
          {Array.from({ length: 48 }).map((_, i) => (
            <div key={i} className="flex-1 min-w-0 bg-surface-hover rounded-[2px]" />
          ))}
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <p className="text-xs text-secondary italic">
        Unable to load schedule
      </p>
    );
  }

  return <StatusBarTimeline schedule={data} buildingHours={buildingHours} now={formattedTime} />;
}
