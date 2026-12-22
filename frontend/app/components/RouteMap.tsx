"use client";

import { useEffect, useMemo } from "react";
import { divIcon } from "leaflet";
import { MapContainer, Marker, Polyline, Popup, TileLayer, useMap } from "react-leaflet";
import type { LatLngBoundsExpression, LatLngExpression } from "leaflet";
import type { Depot, RoutePlan, Stop } from "./api";

const routeColors = ["#4d82ee", "#49a17e", "#e88e43", "#8370d2", "#d76e83", "#3b9eb1"];

function FitMap({ positions }: { positions: LatLngExpression[] }) {
  const map = useMap();
  const bounds = useMemo(
    () => positions.length > 1 ? positions as LatLngBoundsExpression : null,
    [positions],
  );

  useEffect(() => {
    if (bounds) map.fitBounds(bounds, { padding: [30, 30], maxZoom: 14 });
  }, [bounds, map]);

  return null;
}

export default function RouteMap({
  depot,
  stops,
  plan,
}: {
  depot: Depot;
  stops: Stop[];
  plan: RoutePlan | null;
}) {
  const center: LatLngExpression = [depot.latitude, depot.longitude];
  const stopAssignments = new Map(
    (plan?.bus_routes ?? []).flatMap((route, routeIndex) =>
      route.stops.map((stop) => [
        stop.stop_id,
        { busId: route.bus_id, color: routeColors[routeIndex % routeColors.length], sequence: stop.sequence },
      ] as const),
    ),
  );
  const unassignedIds = new Set((plan?.unassigned_stops ?? []).map((stop) => stop.stop_id));
  const positions: LatLngExpression[] = [
    center,
    ...stops.map((stop) => [stop.latitude, stop.longitude] as LatLngExpression),
  ];
  const depotIcon = divIcon({
    className: "route-depot-icon",
    html: "<span>D</span>",
    iconSize: [28, 28],
    iconAnchor: [14, 14],
  });

  return (
    <MapContainer center={center} zoom={12} scrollWheelZoom={false} className="leaflet-route-map">
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <FitMap positions={positions} />
      {(plan?.bus_routes ?? []).map((route, index) => (
        route.path.length > 1 && (
          <Polyline
            key={route.bus_id}
            positions={route.path.map((point) => [point.latitude, point.longitude] as LatLngExpression)}
            pathOptions={{ color: routeColors[index % routeColors.length], weight: 4, opacity: 0.82 }}
          >
            <Popup>{route.bus_id} · {route.stops.length} stops · {route.distance_km.toFixed(2)} km</Popup>
          </Polyline>
        )
      ))}
      <Marker position={center} icon={depotIcon}>
        <Popup>{depot.name} · school/depot</Popup>
      </Marker>
      {stops.map((stop) => {
        const assignment = stopAssignments.get(stop.stop_id);
        const isUnassigned = unassignedIds.has(stop.stop_id) || !assignment;
        const color = isUnassigned ? "#df8b42" : assignment.color;
        const icon = divIcon({
          className: "route-stop-icon",
          html: `<span style="--marker-color:${color}">${assignment?.sequence ?? "!"}</span>`,
          iconSize: [24, 24],
          iconAnchor: [12, 12],
        });
        return (
          <Marker
            key={stop.stop_id}
            position={[stop.latitude, stop.longitude]}
            icon={icon}
          >
            <Popup>
              <strong>{stop.name}</strong><br />
              {assignment
                ? `${assignment.busId} · stop ${assignment.sequence}`
                : isUnassigned ? "Unassigned pickup stop" : "Pickup stop"}
            </Popup>
          </Marker>
        );
      })}
    </MapContainer>
  );
}
