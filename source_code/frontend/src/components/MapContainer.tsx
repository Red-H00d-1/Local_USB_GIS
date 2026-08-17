import React, { useRef, useState, useMemo, useCallback, useEffect } from 'react';
import Map, { Source, Layer, NavigationControl, Marker } from 'react-map-gl/maplibre';
import type { MapRef } from 'react-map-gl/maplibre';
import maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import './MapContainer.css';
import type { Observer, ObserverId } from '../App';

interface ViewshedEntry {
  url: string;
  coordinates: number[][];
}

interface ContextMenuState {
  x: number;
  y: number;
  lng: number;
  lat: number;
}

// Haversine distance in metres between two [lng,lat] points
function haversineMetres(a: [number, number], b: [number, number]): number {
  const R = 6371000;
  const toRad = (d: number) => (d * Math.PI) / 180;
  const dLat = toRad(b[1] - a[1]);
  const dLng = toRad(b[0] - a[0]);
  const s = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(a[1])) * Math.cos(toRad(b[1])) * Math.sin(dLng / 2) ** 2;
  return R * 2 * Math.atan2(Math.sqrt(s), Math.sqrt(1 - s));
}

interface MapContainerProps {
  showBuildings: boolean;
  showTrees: boolean;
  showRoads: boolean;
  showContours?: boolean;
  observerHeight?: number;
  foliageDensity: number;
  terrainExaggeration: number;
  observers: Observer[];
  activeObserverId: ObserverId;
  updateObserver: (id: ObserverId, patch: Partial<Observer>) => void;
  isMeasuring: boolean;
}

const OBSERVER_ORDER: ObserverId[] = ['ALPHA', 'BRAVO', 'CHARLIE', 'DELTA'];

const MapContainer: React.FC<MapContainerProps> = ({
  showBuildings, showTrees, showRoads, showContours = true,
  foliageDensity, terrainExaggeration,
  observers, activeObserverId, updateObserver, isMeasuring
}) => {
  const mapRef = useRef<MapRef>(null);
  const [isComputing, setIsComputing] = useState(false);
  const latRef = useRef<HTMLSpanElement>(null);
  const lngRef = useRef<HTMLSpanElement>(null);
  const elevRef = useRef<HTMLSpanElement>(null);
  const centerLatRef = useRef<HTMLSpanElement>(null);
  const centerLngRef = useRef<HTMLSpanElement>(null);

  const [viewsheds, setViewsheds] = useState<Record<string, ViewshedEntry>>({});
  const [contextMenu, setContextMenu] = useState<ContextMenuState | null>(null);
  const [measurePoints, setMeasurePoints] = useState<[number, number][]>([]);
  const [measureDistance, setMeasureDistance] = useState(0);
  const [isMacroView, setIsMacroView] = useState(false);
  const host = window.location.hostname;

  // Clear measure points when mode is toggled off
  useEffect(() => {
    if (!isMeasuring) {
      setMeasurePoints([]);
      setMeasureDistance(0);
    }
    // Also toggle a CSS class on the map container for crosshair cursor
    const container = mapRef.current?.getMap().getContainer();
    if (container) {
      container.classList.toggle('map-measuring', isMeasuring);
    }
  }, [isMeasuring]);

  const toggleMacroView = useCallback(() => {
    if (!mapRef.current) return;
    if (isMacroView) {
      mapRef.current.getMap().flyTo({ zoom: 14, pitch: 70, duration: 1500 });
    } else {
      mapRef.current.getMap().flyTo({ zoom: 10, pitch: 0, bearing: 0, duration: 1500 });
    }
    setIsMacroView(v => !v);
  }, [isMacroView]);

  const onMove = useCallback((e: any) => {
    if (centerLatRef.current) centerLatRef.current.textContent = `${e.viewState.latitude.toFixed(6)}°`;
    if (centerLngRef.current) centerLngRef.current.textContent = `${e.viewState.longitude.toFixed(6)}°`;
  }, []);

  const onMouseMove = useCallback((e: any) => {
    if (!mapRef.current) return;
    const map = mapRef.current.getMap();
    const elev = map.queryTerrainElevation(e.lngLat) || 0;
    if (latRef.current) latRef.current.textContent = `${e.lngLat.lat.toFixed(6)}°`;
    if (lngRef.current) lngRef.current.textContent = `${e.lngLat.lng.toFixed(6)}°`;
    if (elevRef.current) elevRef.current.textContent = `${Math.round(elev)} m`;
  }, []);

  // Dismiss context menu on map click
  const onMapClick = useCallback(async (e: any) => {
    setContextMenu(null);

    if (isMeasuring) {
      const pt: [number, number] = [e.lngLat.lng, e.lngLat.lat];
      setMeasurePoints(prev => {
        const next = [...prev, pt];
        let dist = 0;
        for (let i = 1; i < next.length; i++) dist += haversineMetres(next[i - 1], next[i]);
        setMeasureDistance(dist);
        return next;
      });
      return;
    }

    // Normal click → place viewshed for active observer
    await computeViewshed(e.lngLat.lng, e.lngLat.lat, activeObserverId);
  }, [isMeasuring, activeObserverId]);

  const computeViewshed = async (lng: number, lat: number, observerId: ObserverId) => {
    setIsComputing(true);
    let finalLat = lat;
    let finalLng = lng;

    try {
      // Attempt to snap to nearest road
      const snapRes = await fetch(`http://${host}:8081/nearest_road?lat=${lat}&lon=${lng}`);
      if (snapRes.ok) {
        const snapData = await snapRes.json();
        finalLat = snapData.lat;
        finalLng = snapData.lon;
      }
    } catch (e) {
      console.warn("Road snap failed", e);
    }

    updateObserver(observerId, { lat: finalLat, lng: finalLng });

    try {
      const res = await fetch(`http://${host}:8081/viewshed?lat=${finalLat}&lon=${finalLng}&radius=5000`);
      if (res.ok) {
        const data = await res.json();
        setViewsheds(prev => ({ ...prev, [observerId]: { url: data.image, coordinates: data.coordinates } }));
        updateObserver(observerId, {
          isActive: true,
          radius_km: data.radius_km || '5.0',
          coverage_km2: data.coverage_km2 || '0',
          elevation_m: data.elevation_m || '0'
        });
      }
    } catch (err) {
      console.error('Viewshed failed', err);
    } finally {
      setIsComputing(false);
    }
  };

  const onContextMenu = useCallback((e: any) => {
    e.preventDefault?.();
    const orig = e.originalEvent as MouseEvent;
    const container = mapRef.current?.getMap().getContainer();
    const rect = container?.getBoundingClientRect();
    const rawX = rect ? orig.clientX - rect.left : orig.offsetX;
    const rawY = rect ? orig.clientY - rect.top : orig.offsetY;
    const menuW = 200, menuH = 160;
    const maxX = rect ? rect.width  - menuW : rawX;
    const maxY = rect ? rect.height - menuH : rawY;
    const x = Math.min(rawX, maxX);
    const y = Math.min(rawY, maxY);
    setContextMenu({ x, y, lng: e.lngLat.lng, lat: e.lngLat.lat });
  }, []);

  // Measure GeoJSON
  const measureGeoJSON = useMemo(() => ({
    type: 'FeatureCollection' as const,
    features: [
      ...(measurePoints.length > 1 ? [{
        type: 'Feature' as const,
        geometry: { type: 'LineString' as const, coordinates: measurePoints },
        properties: {}
      }] : []),
      ...measurePoints.map((pt, i) => ({
        type: 'Feature' as const,
        geometry: { type: 'Point' as const, coordinates: pt },
        properties: { index: i }
      }))
    ]
  }), [measurePoints]);

  const mapStyle = useMemo(() => ({
    version: 8,
    sources: {
      'terrain-source': {
        type: 'raster-dem',
        tiles: [`http://${host}:8081/elevation/{z}/{x}/{y}.png?v=4`],
        encoding: 'terrarium',
        tileSize: 256,
        maxzoom: 14
      },
      'hillshade-source': {
        type: 'raster-dem',
        tiles: [`http://${host}:8081/elevation/{z}/{x}/{y}.png?v=4`],
        encoding: 'terrarium',
        tileSize: 256,
        maxzoom: 14
      },
      'visual-source': {
        type: 'raster',
        tiles: [`http://${host}:8081/satellite_{z}_{x}_{y}.png`],
        tileSize: 256,
        minzoom: 5,
        maxzoom: 14
      }
    },
    glyphs: 'https://protomaps.github.io/basemaps-assets/fonts/{fontstack}/{range}.pbf',
    layers: [
      { id: 'background', type: 'background', paint: { 'background-color': '#0f172a' } },
      {
        id: 'visual-layer',
        type: 'raster',
        source: 'visual-source',
        paint: { 'raster-opacity': 0.85, 'raster-saturation': -0.2, 'raster-contrast': 0.1 }
      },
      {
        id: 'hillshade-layer',
        type: 'hillshade',
        source: 'hillshade-source',
        paint: {
          'hillshade-exaggeration': 0.6,
          'hillshade-shadow-color': '#000000',
          'hillshade-highlight-color': '#ffffff',
          'hillshade-accent-color': '#0f172a'
        }
      }
    ]
  }), [host]);

  const formatDist = (m: number) => m >= 1000 ? `${(m / 1000).toFixed(2)} km` : `${Math.round(m)} m`;

  useEffect(() => {
    const handleExport = () => {
      if (!mapRef.current) return;
      const map = mapRef.current.getMap();
      const canvas = map.getCanvas();
      const dataUrl = canvas.toDataURL('image/png');
      const a = document.createElement('a');
      a.href = dataUrl;
      a.download = `TacticalGIS_Export_${new Date().getTime()}.png`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    };

    window.addEventListener('export-map', handleExport as any);
    return () => window.removeEventListener('export-map', handleExport as any);
  }, []);

  return (
    <div className="map-wrapper">
      <Map
        ref={mapRef}
        preserveDrawingBuffer={true}
        initialViewState={{ longitude: 74.255672, latitude: 34.525889, zoom: 13, pitch: 70, bearing: -45 }}
        mapStyle={mapStyle as any}
        terrain={{ source: 'terrain-source', exaggeration: terrainExaggeration }}
        mapLib={maplibregl as any}
        onMouseMove={onMouseMove}
        onMove={onMove}
        onClick={onMapClick}
        onContextMenu={onContextMenu}
        minZoom={5}
        maxZoom={20}
        style={{ cursor: isMeasuring ? 'crosshair' : 'default' }}
      >
        <NavigationControl position="bottom-right" />

        {/* Roads */}
        {showRoads && (
          <Source id="roads-source" type="vector" tiles={[`http://${host}:8081/roads/{z}/{x}/{y}.pbf`]} minzoom={10} maxzoom={14}>
            <Layer id="roads-layer" source="roads-source" type="line" source-layer="sql_statement" paint={{ 'line-color': '#f59e0b', 'line-width': 2, 'line-opacity': 0.8 }} />
            <Layer id="roads-label-layer" source="roads-source" type="symbol" source-layer="sql_statement" layout={{
              'symbol-placement': 'line',
              'text-field': ['get', 'name'],
              'text-size': 12,
              'text-font': ['Noto Sans Regular'],
            }} paint={{
              'text-color': '#ffffff',
              'text-halo-color': '#000000',
              'text-halo-width': 1.5
            }} />
          </Source>
        )}

        {/* Contours */}
        {showContours && (
          <Source id="contours-source" type="vector" tiles={[`http://${host}:8081/contours_tiles/{z}/{x}/{y}.pbf`]} minzoom={14} maxzoom={14}>
            <Layer id="contours-layer" source="contours-source" type="line" source-layer="contours" paint={{
              'line-color': '#000000',
              'line-opacity': 0.6,
              'line-width': ['match', ['%', ['get', 'elev'], 50], 0, 1.5, 0.5] as any
            }} />
            <Layer id="contours-label-layer" source="contours-source" type="symbol" source-layer="contours" filter={['==', ['%', ['get', 'elev'], 50], 0]} layout={{
              'symbol-placement': 'line',
              'text-field': ['concat', ['to-string', ['get', 'elev']], 'm'],
              'text-size': 10,
              'text-font': ['Noto Sans Regular'],
            }} paint={{
              'text-color': '#eab308',
              'text-halo-color': '#000000',
              'text-halo-width': 1
            }} />
          </Source>
        )}

        {/* Viewsheds — one per observer */}
        {OBSERVER_ORDER.map(id => {
          const vs = viewsheds[id];
          const obs = observers.find(o => o.id === id);
          if (!vs || !obs) return null;
          return (
            <Source key={id} id={`viewshed-source-${id}`} type="image" url={vs.url} coordinates={vs.coordinates as [[number,number],[number,number],[number,number],[number,number]]}>
              <Layer id={`viewshed-layer-${id}`} type="raster" paint={{ 'raster-opacity': 0.85, 'raster-fade-duration': 0 }} />
            </Source>
          );
        })}

        {/* Observer Pins */}
        {observers.map(obs => {
          if (obs.lat === null || obs.lng === null) return null;
          const isActive = obs.id === activeObserverId;
          return (
            <Marker key={obs.id} longitude={obs.lng} latitude={obs.lat} anchor="center">
              <div
                className={`observer-pin ${isActive ? 'pulse-slow' : ''}`}
                style={{
                  width: isActive ? 16 : 12,
                  height: isActive ? 16 : 12,
                  borderRadius: '50%',
                  background: obs.color,
                  border: `2px solid ${isActive ? '#ffffff' : 'rgba(255,255,255,0.4)'}`,
                  boxShadow: `0 0 ${isActive ? 12 : 6}px ${obs.color}`,
                  pointerEvents: 'none'
                }}
              />
            </Marker>
          );
        })}

        {/* Buildings (Native MapLibre 3D, color-coded by height) */}
        {showBuildings && (
          <Source id="buildings-source" type="vector" tiles={[`http://${host}:8081/buildings/{z}/{x}/{y}.pbf`]} minzoom={14} maxzoom={15}>
            <Layer
              id="buildings-layer"
              source="buildings-source"
              type="fill-extrusion"
              source-layer="sql_statement"
              paint={{
                'fill-extrusion-color': [
                  'step', ['to-number', ['get', 'area_in_meters']],
                  '#1e3a5f',    // Low-rise (< 100m²)
                  100, '#2563eb', // Mid-rise (100 - 1000m²)
                  1000, '#f59e0b' // Large-complex (> 1000m²)
                ] as any,
                'fill-extrusion-opacity': 0.85,
                'fill-extrusion-base': 0,
                'fill-extrusion-height': [
                  'interpolate', ['linear'], ['coalesce', ['to-number', ['get', 'area_in_meters']], 100],
                  10, 3, 100, 5, 500, 8, 2000, 12, 5000, 15
                ] as any
              }}
            />
          </Source>
        )}

        {/* 3D Trees */}
        {showTrees && (
          <Source id="trees-source" type="vector" tiles={[`http://${host}:8081/trees/{z}/{x}/{y}.pbf`]} minzoom={12} maxzoom={15}>
            <Layer
              id="trees-3d"
              source="trees-source"
              type="fill-extrusion"
              source-layer="trees"
              filter={['all', ['>=', ['get', 'density'], 0], ['<=', ['get', 'density'], foliageDensity]]}
              paint={{
                'fill-extrusion-color': '#10b981',
                'fill-extrusion-opacity': 0.8,
                'fill-extrusion-height': ['get', 'height'],
                'fill-extrusion-base': ['get', 'min_height']
              }}
            />
          </Source>
        )}

        {/* Distance Measurement overlay */}
        {measurePoints.length > 0 && (
          <Source id="measure-source" type="geojson" data={measureGeoJSON}>
            <Layer id="measure-line" type="line" filter={['==', '$type', 'LineString']} paint={{
              'line-color': '#22d3ee',
              'line-width': 2,
              'line-dasharray': [4, 2]
            }} />
            <Layer id="measure-points" type="circle" filter={['==', '$type', 'Point']} paint={{
              'circle-radius': 5,
              'circle-color': '#22d3ee',
              'circle-stroke-color': '#ffffff',
              'circle-stroke-width': 1.5
            }} />
          </Source>
        )}
      </Map>

      {/* Tactical Overlays */}
      <div className={`crosshair center ${isComputing ? 'pulse-slow neon-text-red' : ''}`}></div>
      <div className="scan-line"></div>

      {isComputing && (
        <div className="computing-overlay">
          <div className="computing-text neon-text-cyan pulse-slow">COMPUTING LINE OF SIGHT...</div>
        </div>
      )}

      {/* Macro View Button */}
      <button className="macro-view-btn glass-panel neon-text-cyan" onClick={toggleMacroView}>
        {isMacroView ? 'TACTICAL VIEW' : 'MACRO VIEW'}
      </button>

      {/* Shutdown Button */}
      <button
        className="shutdown-btn glass-panel neon-text-red"
        onClick={async () => {
          try { await fetch(`http://${host}:8081/api/shutdown`); } catch (_) {}
          window.close();
        }}
        style={{ position: 'absolute', top: '180px', right: '24px', zIndex: 10, border: '1px solid #ef4444', background: 'rgba(239,68,68,0.1)', cursor: 'pointer', padding: '10px 15px', fontWeight: 'bold' }}>
        [ POWER OFF ]
      </button>

      {/* Distance HUD */}
      {isMeasuring && (
        <div className="measure-hud glass-panel" style={{ position: 'absolute', bottom: '60px', left: '50%', transform: 'translateX(-50%)', zIndex: 10, padding: '8px 18px', display: 'flex', gap: '12px', alignItems: 'center' }}>
          <span className="neon-text-cyan" style={{ fontSize: '11px', letterSpacing: '1px' }}>MEASURE MODE</span>
          {measurePoints.length > 1 && (
            <span className="neon-text-cyan" style={{ fontWeight: 'bold' }}>
              {formatDist(measureDistance)}
            </span>
          )}
          {measurePoints.length > 0 && (
            <button
              onClick={() => { setMeasurePoints([]); setMeasureDistance(0); }}
              style={{ background: 'none', border: '1px solid #22d3ee', color: '#22d3ee', padding: '2px 8px', cursor: 'pointer', fontSize: '10px' }}>
              CLEAR
            </button>
          )}
          {measurePoints.length === 0 && <span style={{ fontSize: '11px', opacity: 0.6 }}>Click map to add waypoints</span>}
        </div>
      )}

      {/* Right-Click Context Menu */}
      {contextMenu && (
        <div
          className="context-menu glass-panel"
          style={{ position: 'absolute', left: contextMenu.x, top: contextMenu.y, zIndex: 20, minWidth: '190px', padding: '6px 0' }}
          onMouseLeave={() => setContextMenu(null)}
        >
          <button className="ctx-item" onClick={() => { setContextMenu(null); computeViewshed(contextMenu.lng, contextMenu.lat, activeObserverId); }}>
            📍 Set Viewshed Here
          </button>
          <button className="ctx-item" onClick={() => {
            navigator.clipboard.writeText(`${contextMenu.lat.toFixed(6)}, ${contextMenu.lng.toFixed(6)}`);
            setContextMenu(null);
          }}>
            📋 Copy Coordinates
          </button>
          <div className="ctx-separator" />
          {observers.filter(o => o.id !== activeObserverId).map(obs => (
            <button key={obs.id} className="ctx-item" style={{ color: obs.color }} onClick={() => {
              setContextMenu(null);
              computeViewshed(contextMenu.lng, contextMenu.lat, obs.id);
            }}>
              🎯 Set {obs.label} Here
            </button>
          ))}
        </div>
      )}

      {/* Center Position HUD */}
      <div className="center-coordinates-hud glass-panel">
        <div className="hud-title neon-text-cyan">CENTER POS</div>
        <div className="hud-row"><span>LAT:</span><span className="hud-value" ref={centerLatRef}>34.525889°</span></div>
        <div className="hud-row"><span>LNG:</span><span className="hud-value" ref={centerLngRef}>74.255672°</span></div>
      </div>

      {/* Live Telemetry HUD */}
      <div className="coordinates-hud glass-panel">
        <div className="hud-title neon-text-cyan">LIVE TELEMETRY</div>
        <div className="hud-row"><span>LAT:</span><span className="hud-value" ref={latRef}>0.000000°</span></div>
        <div className="hud-row"><span>LNG:</span><span className="hud-value" ref={lngRef}>0.000000°</span></div>
        <div className="hud-row"><span>ELEV:</span><span className="hud-value" ref={elevRef}>0 m</span></div>
      </div>
    </div>
  );
};

export default MapContainer;
