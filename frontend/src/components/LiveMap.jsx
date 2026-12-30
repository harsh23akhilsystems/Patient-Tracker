import L from 'leaflet';
import { useEffect, useMemo, useState } from 'react';
import {
  AttributionControl, MapContainer, Marker, Polyline, TileLayer, Tooltip, useMap, useMapEvents,
  ZoomControl,
} from 'react-leaflet';
import { initials } from '../lib/format.js';
import { hospitalBoxes, placeTags } from '../lib/tags.js';

const hospitalIcon = L.divIcon({
  className: 'pin',
  html: '<span class="pin-hospital" aria-hidden="true">+</span>',
  iconSize: [34, 34],
});

function patientIcon({ name, tone, stale, simulated }, selected) {
  // initials() strips everything but letters, so this markup is safe.
  const classes = ['pin-patient', `tone-${tone}`, stale && 'is-stale', simulated && 'is-simulated',
    selected && 'is-selected'].filter(Boolean).join(' ');
  return L.divIcon({
    className: 'pin',
    html: `<span class="${classes}">${name === 'You' ? 'You' : initials(name)}</span>`,
    iconSize: [36, 36],
  });
}

/** Refits when the selection, the hospital or the set of people changes, not on every movement,
 *  so the map does not fight someone who is panning it. */
function FitView({ hospital, patients, selectedId }) {
  const map = useMap();
  const key = `${hospital.lat},${hospital.lng}|${selectedId}|${patients.map((p) => p.id).sort().join()}`;
  useEffect(() => {
    const selected = patients.filter((p) => p.id === selectedId);
    const shown = selected.length ? selected : patients;
    const points = [[hospital.lat, hospital.lng], ...shown.map((p) => [p.lat, p.lng])];
    // Not animated: Leaflet throws if the map is removed (e.g. sign-out) mid-animation.
    map.fitBounds(L.latLngBounds(points), {
      // Extra room on the right for the name tags.
      paddingTopLeft: [40, 40], paddingBottomRight: [130, 48], maxZoom: 15, animate: false,
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, key]);
  useEffect(() => {
    const observer = new ResizeObserver(() => map.invalidateSize());
    observer.observe(map.getContainer());
    return () => observer.disconnect();
  }, [map]);
  return null;
}

/** Name tags depend on the zoom: people who are neighbours on a wide view are apart up close. */
function PatientMarkers({ hospital, patients, selectedId, onSelect }) {
  const map = useMap();
  const [zoom, setZoom] = useState(() => map.getZoom());
  useMapEvents({ zoomend: () => setZoom(map.getZoom()) });
  const pixels = ({ lat, lng }) => map.project([lat, lng], zoom);
  const ordered = [...patients].sort((a, b) => (b.id === selectedId) - (a.id === selectedId));
  const spots = placeTags(
    ordered.map((p) => ({ id: p.id, text: p.tag, x: pixels(p).x, y: pixels(p).y })),
    hospitalBoxes(pixels(hospital), hospital.name),
  );
  return patients.map((patient) => (
    <PatientMarker key={patient.id} patient={patient} spot={spots[patient.id]}
      selected={patient.id === selectedId} onSelect={onSelect} />
  ));
}

function PatientMarker({ patient, spot, selected, onSelect }) {
  const { name, tag, tone, stale, simulated } = patient;
  const icon = useMemo(
    () => patientIcon({ name, tone, stale, simulated }, selected),
    [name, tone, stale, simulated, selected],
  );
  return (
    <Marker
      position={[patient.lat, patient.lng]}
      icon={icon}
      title={name}
      alt={`${name}${simulated ? ' (simulated position)' : ''}`}
      zIndexOffset={selected ? 1000 : 0}
      eventHandlers={onSelect && { click: () => onSelect(patient.id) }}
    >
      {tag && spot && (
        // Leaflet reads the side and offset only once, so a new spot needs a new tooltip.
        <Tooltip key={`${spot.side}${spot.dy}`} permanent direction={spot.side}
          offset={[spot.side === 'right' ? 20 : -20, spot.dy]} className="map-tag">
          {tag}
        </Tooltip>
      )}
    </Marker>
  );
}

export default function LiveMap({ hospital, patients, path, selectedId, onSelect }) {
  return (
    <MapContainer className="map" center={[hospital.lat, hospital.lng]} zoom={13}
      zoomControl={false} attributionControl={false}>
      <ZoomControl position="topright" />
      <AttributionControl position="bottomleft" prefix={false} />
      <TileLayer
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors, routing by <a href="https://project-osrm.org/">OSRM</a>'
        maxZoom={19}
      />
      {path && <Polyline positions={path} pathOptions={{ color: '#174a63', weight: 5, opacity: 0.9 }} />}
      <Marker position={[hospital.lat, hospital.lng]} icon={hospitalIcon} alt={hospital.name}>
        <Tooltip permanent direction="right" offset={[19, 0]} className="map-tag hospital">
          {hospital.name}
        </Tooltip>
      </Marker>
      <PatientMarkers hospital={hospital} patients={patients} selectedId={selectedId} onSelect={onSelect} />
      <FitView hospital={hospital} patients={patients} selectedId={selectedId} />
    </MapContainer>
  );
}
