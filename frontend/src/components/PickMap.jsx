import { useEffect } from 'react';
import {
  AttributionControl, MapContainer, Marker, TileLayer, useMap, useMapEvents, ZoomControl,
} from 'react-leaflet';
import { hospitalIcon } from '../lib/hospitalIcon.js';

function Clicks({ onPick }) {
  useMapEvents({ click: ({ latlng }) => onPick(latlng.wrap()) });
  return null;
}

/** Moves only when asked to, so that a click does not shift the map under the pointer. */
function View({ view }) {
  const map = useMap();
  useEffect(() => {
    map.setView([view.lat, view.lng], view.zoom, { animate: false });
  }, [map, view]);
  return null;
}

/** Click, or drag the pin, to choose a point. `point` may be null; `view` is where to look. */
export default function PickMap({ point, view, onPick }) {
  return (
    <MapContainer className="map pick-map" center={[view.lat, view.lng]} zoom={view.zoom}
      zoomControl={false} attributionControl={false}>
      <ZoomControl position="topright" />
      <AttributionControl position="bottomleft" prefix={false} />
      <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" maxZoom={19}
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' />
      {point && (
        <Marker position={[point.lat, point.lng]} icon={hospitalIcon} title="Chosen position" draggable
          eventHandlers={{ dragend: ({ target }) => onPick(target.getLatLng().wrap()) }} />
      )}
      <Clicks onPick={onPick} />
      <View view={view} />
    </MapContainer>
  );
}
