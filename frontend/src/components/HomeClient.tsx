"use client";

import { useCallback, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import dynamic from "next/dynamic";
import Sidebar from "@/components/Sidebar";
import { MapPlaceholder } from "@/components/MapPlaceholder";
import { FacilityStatus } from "@/types";
import { useDateTimeContext } from "@/lib/DateTimeContext";
import { getUpdatedAccordionItems } from "@/utils/accordion";

// Loaded in its own chunk so mapbox-gl doesn't block the sidebar from hydrating
const Map = dynamic(() => import("@/components/Map"), {
  ssr: false,
  loading: () => (
    <div className="relative w-full h-full">
      <MapPlaceholder />
    </div>
  ),
});

async function fetchFacilities(
  date: string,
  time: string,
): Promise<FacilityStatus> {
  const res = await fetch(`/api/facilities?date=${date}&time=${time}`);
  if (!res.ok) {
    throw new Error("Failed to fetch facilities");
  }
  return res.json();
}

export default function HomeClient({
  initialData,
}: {
  initialData?: FacilityStatus;
}) {
  const { formattedDate, formattedTime, selectedDateTime } =
    useDateTimeContext();
  const [expandedItems, setExpandedItems] = useState<string[]>([]);
  const [scrollToBuildingId, setScrollToBuildingId] = useState<string | null>(
    null,
  );

  const {
    data: facilityData,
    isLoading,
    isFetching,
    error,
  } = useQuery({
    queryKey: ["facilities", formattedDate, formattedTime],
    queryFn: () => fetchFacilities(formattedDate, formattedTime),
    // Server-rendered data only seeds the query for the exact time it was fetched for
    initialData:
      initialData?.timestamp === selectedDateTime.toISOString()
        ? initialData
        : undefined,
    // Keep the previous list on screen (dimmed) while a new date/time loads
    placeholderData: keepPreviousData,
  });

  const handleToggleBuilding = useCallback(
    (id: string, options?: { scroll?: boolean }) => {
      setExpandedItems((prev) => getUpdatedAccordionItems(id, prev));
      if (options?.scroll) {
        setScrollToBuildingId(id);
      }
    },
    [],
  );

  const handleMarkerClick = useCallback(
    (id: string) => handleToggleBuilding(id, { scroll: true }),
    [handleToggleBuilding],
  );
  const handleBuildingClick = useCallback(
    (id: string) => handleToggleBuilding(id),
    [handleToggleBuilding],
  );

  if (error) {
    return (
      <div className="h-screen flex items-center justify-center">
        <div className="text-destructive text-lg">Error: {error.message}</div>
      </div>
    );
  }

  return (
    <div className="relative h-dvh overflow-hidden">
      <main className="h-full overflow-hidden flex flex-col md:flex-row">
        {/* Map - Top on mobile, Right on desktop */}
        <div className="h-[40dvh] md:h-full w-full md:w-[63%] order-1 md:order-2 shrink-0">
          <Map
            facilityData={facilityData || null}
            onMarkerClick={handleMarkerClick}
          />
        </div>

        {/* Sidebar - Bottom on mobile, Left on desktop */}
        <div className="flex-1 min-h-0 md:flex-none md:h-full w-full md:w-[37%] order-2 md:order-1 overflow-hidden border-t md:border-t-0 md:border-r border-border-subtle">
          <Sidebar
            facilityData={facilityData || null}
            expandedItems={expandedItems}
            setExpandedItems={setExpandedItems}
            onBuildingClick={handleBuildingClick}
            scrollToBuildingId={scrollToBuildingId}
            isFetching={isFetching && !isLoading}
          />
        </div>
      </main>
    </div>
  );
}
