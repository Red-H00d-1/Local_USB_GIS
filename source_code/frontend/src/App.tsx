import React, { useState } from 'react';
import MapContainer from './components/MapContainer';
import Sidebar from './components/Sidebar';
import TopBar from './components/TopBar';
import IconBar from './components/IconBar';
import './App.css';

export type ObserverId = 'ALPHA' | 'BRAVO' | 'CHARLIE' | 'DELTA';

export interface Observer {
  id: ObserverId;
  label: string;
  color: string;        // CSS color for the pin and overlay tint
  lat: number | null;
  lng: number | null;
  isActive: boolean;    // has a viewshed been computed?
  radius_km: string;
  coverage_km2: string;
  elevation_m: string;
}

const DEFAULT_OBSERVERS: Observer[] = [
  { id: 'ALPHA',   label: 'OP ALPHA',   color: '#22c55e', lat: null, lng: null, isActive: false, radius_km: '5', coverage_km2: '0', elevation_m: '0' },
  { id: 'BRAVO',   label: 'OP BRAVO',   color: '#eab308', lat: null, lng: null, isActive: false, radius_km: '5', coverage_km2: '0', elevation_m: '0' },
  { id: 'CHARLIE', label: 'OP CHARLIE', color: '#3b82f6', lat: null, lng: null, isActive: false, radius_km: '5', coverage_km2: '0', elevation_m: '0' },
  { id: 'DELTA',   label: 'OP DELTA',   color: '#a855f7', lat: null, lng: null, isActive: false, radius_km: '5', coverage_km2: '0', elevation_m: '0' },
];

const App: React.FC = () => {
  const [showBuildings, setShowBuildings] = useState(true);
  const [showTrees] = useState(true);
  const [showRoads, setShowRoads] = useState(true);
  const [showContours] = useState(true);
  const [foliageDensity, setFoliageDensity] = useState(55);
  const [observerHeight] = useState<number>(1.8);
  const [terrainExaggeration, setTerrainExaggeration] = useState(2.1);
  const [isMeasuring, setIsMeasuring] = useState(false);

  // Multi-observer state
  const [observers, setObservers] = useState<Observer[]>(DEFAULT_OBSERVERS);
  const [activeObserverId, setActiveObserverId] = useState<ObserverId>('ALPHA');

  const updateObserver = (id: ObserverId, patch: Partial<Observer>) => {
    setObservers(prev => prev.map(o => o.id === id ? { ...o, ...patch } : o));
  };



  const handleExport = () => {
    window.dispatchEvent(new CustomEvent('export-map'));
  };

  return (
    <div className="app-container">
      <TopBar isMeasuring={isMeasuring} onToggleMeasure={() => setIsMeasuring(m => !m)} onExportScreenshot={handleExport} />
      <div className="main-content">
        <IconBar />
        <div className="map-area">
          <MapContainer
            showBuildings={showBuildings}
            showTrees={showTrees}
            showRoads={showRoads}
            showContours={showContours}
            foliageDensity={foliageDensity}
            observerHeight={observerHeight}
            terrainExaggeration={terrainExaggeration}
            observers={observers}
            activeObserverId={activeObserverId}
            updateObserver={updateObserver}
            isMeasuring={isMeasuring}
          />
          <Sidebar
            showBuildings={showBuildings}
            showRoads={showRoads}
            foliageDensity={foliageDensity}
            terrainExaggeration={terrainExaggeration}
            observers={observers}
            activeObserverId={activeObserverId}
            onSelectObserver={setActiveObserverId}
            onToggleBuildings={() => setShowBuildings(!showBuildings)}
            onToggleRoads={() => setShowRoads(!showRoads)}
            onFoliageDensityChange={setFoliageDensity}
            onTerrainExaggerationChange={setTerrainExaggeration}
          />
        </div>
      </div>
    </div>
  );
};

export default App;
