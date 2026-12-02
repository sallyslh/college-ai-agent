import L from "leaflet";

// Leaflet's default marker icon references image paths that don't survive
// a bundler build (Vite included) -- without this, markers render as
// broken images. Pulling the icon assets from a CDN keeps this simple and
// avoids needing to copy image files into the build output by hand.
// Shared by every place that plots a branch pin (the Branches page and
// the inline chat map), so there's one definition to keep in sync.
export const branchMarkerIcon = new L.Icon({
  iconUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png",
  iconRetinaUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png",
  shadowUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png",
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  shadowSize: [41, 41],
});
