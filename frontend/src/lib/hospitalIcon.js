import L from 'leaflet';

export const hospitalIcon = L.divIcon({
  className: 'pin',
  html: '<span class="pin-hospital" aria-hidden="true">+</span>',
  iconSize: [34, 34],
});
