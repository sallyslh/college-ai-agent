import { useEffect, useState } from "react";
import { MapContainer, Marker, Popup, TileLayer } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { getBranches } from "../services/api";
import type { Branch } from "../types";
import { branchMarkerIcon } from "../utils/mapIcon";

// Roughly centers Lebanon on first load.
const LEBANON_CENTER: [number, number] = [33.95, 35.85];

interface MarkerGroup {
  key: string;
  lat: number;
  lng: number;
  names: string[];
  region: string | null;
}

// Branches sharing the exact same coordinate (e.g. Akkar 1-4 -- four real,
// distinct branches with no way to place them apart on a map, see
// branch_coordinates.py) collapse into one pin instead of four stacked
// markers hiding each other.
function groupByLocation(branches: (Branch & { lat: number; lng: number })[]): MarkerGroup[] {
  const groups = new Map<string, MarkerGroup>();
  for (const b of branches) {
    const key = `${b.lat},${b.lng}`;
    const existing = groups.get(key);
    if (existing) {
      existing.names.push(b.name);
    } else {
      groups.set(key, { key, lat: b.lat, lng: b.lng, names: [b.name], region: b.region });
    }
  }
  return Array.from(groups.values());
}

// One shared label for a group of branch names at the same pin --
// "Akkar 1"/"Akkar 2"/"Akkar 3"/"Akkar 4" collapse to "Akkar".
function sharedLabel(names: string[]): string {
  if (names.length === 1) return names[0];
  const prefixes = names.map((n) => n.replace(/\s*\d+$/, "").trim());
  return prefixes.every((p) => p === prefixes[0]) ? prefixes[0] : names.join(" / ");
}

export default function Branches() {
  const [branches, setBranches] = useState<Branch[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getBranches()
      .then(setBranches)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load branches."));
  }, []);

  const plottable = (branches ?? []).filter(
    (b): b is Branch & { lat: number; lng: number } => b.lat !== null && b.lng !== null,
  );
  const markerGroups = groupByLocation(plottable);

  return (
    <div className="page-section">
      <div className="page-section-inner">
        <div className="page-section-head">
          <div className="page-section-eyebrow">Find a branch</div>
          <h1 className="page-title">Our branches, on the map.</h1>
          <p className="page-subtitle">
            Every pin is a real CIS College branch. Locations are approximate town-center positions,
            not exact addresses.
          </p>
        </div>

        {error && <p className="page-error">{error}</p>}
        {!error && !branches && <p className="page-loading">Loading branches...</p>}

        {branches && (
          <div className="branches-map-wrap">
            <MapContainer center={LEBANON_CENTER} zoom={9} scrollWheelZoom className="branches-map">
              <TileLayer
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />
              {markerGroups.map((g) => (
                <Marker key={g.key} position={[g.lat, g.lng]} icon={branchMarkerIcon}>
                  <Popup>
                    <strong>{sharedLabel(g.names)}</strong>
                    {g.region && (
                      <>
                        <br />
                        {g.region}
                      </>
                    )}
                  </Popup>
                </Marker>
              ))}
            </MapContainer>
          </div>
        )}
      </div>
    </div>
  );
}
