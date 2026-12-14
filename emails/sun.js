// Sunset time for a place and local calendar date (NOAA / "sunrise equation", about ±1 min).
// Pasted into apps/prayer/index.html and the n8n "Prayer Reminders" code. Returns a Date, or null in polar day/night.
function sunsetAt(lat, lng, ymd) {
  const rad = Math.PI / 180, p = ymd.split('-').map(Number);
  const jd = Date.UTC(p[0], p[1] - 1, p[2], 12) / 86400000 + 2440587.5;
  const n = Math.round(jd - 2451545.0 + 0.0008);
  const js = n - lng / 360;
  const M = (357.5291 + 0.98560028 * js) % 360;
  const C = 1.9148 * Math.sin(M * rad) + 0.02 * Math.sin(2 * M * rad) + 0.0003 * Math.sin(3 * M * rad);
  const L = (M + C + 180 + 102.9372) % 360;
  const tr = 2451545.0 + js + 0.0053 * Math.sin(M * rad) - 0.0069 * Math.sin(2 * L * rad);
  const sd = Math.sin(L * rad) * Math.sin(23.4397 * rad), cd = Math.cos(Math.asin(sd));
  const cw = (Math.sin(-0.833 * rad) - Math.sin(lat * rad) * sd) / (Math.cos(lat * rad) * cd);
  if (cw < -1 || cw > 1) return null;
  return new Date((tr + Math.acos(cw) / rad / 360 - 2440587.5) * 86400000);
}
if (typeof module !== 'undefined') module.exports = { sunsetAt };
