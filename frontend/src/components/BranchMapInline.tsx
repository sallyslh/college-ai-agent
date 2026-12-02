import { useEffect } from "react";
import { MapContainer, Marker, Popup, TileLayer, useMap } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import type { BranchMapPin } from "../types";
import { branchMarkerIcon } from "../utils/mapIcon";

interface BranchMapInlineProps {
  pins: BranchMapPin[];
}

// Fits the view to whatever pins this specific reply actually returned --
// one pin (the common case, e.g. "yes, we have a branch in Byblos") gets
// a close, sensible zoom; several pins (a region-wide list) get a view
// that fits all of them. Has to live inside <MapContainer>, since
// useMap() only works there.
function FitToPins({ pins }: { pins: BranchMapPin[] }) {
  const map = useMap();

  useEffect(() => {
    if (pins.length === 1) {
      map.setView([pins[0].lat, pins[0].lng], 12);
    } else if (pins.length > 1) {
      map.fitBounds(pins.map((p) => [p.lat, p.lng] as [number, number]), { padding: [24, 24] });
    }
    // pins is a fresh array each render from the parent, but its content
    // (this message's pins) never changes after the message is created --
    // depending on length + first pin is enough to avoid refitting on
    // every unrelated re-render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pins.length, pins[0]?.lat, pins[0]?.lng]);

  return null;
}

export default function BranchMapInline({ pins }: BranchMapInlineProps) {
  if (pins.length === 0) return null;

  return (
    <div className="message-branch-map">
      <MapContainer
        center={[pins[0].lat, pins[0].lng]}
        zoom={12}
        scrollWheelZoom={false}
        dragging={pins.length > 1}
        className="message-branch-map-canvas"
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <FitToPins pins={pins} />
        {pins.map((p) => (
          <Marker key={p.name} position={[p.lat, p.lng]} icon={branchMarkerIcon}>
            <Popup>
              <strong>{p.name}</strong>
              {p.region && (
                <>
                  <br />
                  {p.region}
                </>
              )}
            </Popup>
          </Marker>
        ))}
      </MapContainer>
    </div>
  );
}
