import React, { useState } from 'react';
import './Sidebar.css';
import { ChevronDown, ChevronUp } from 'lucide-react';
import type { Observer, ObserverId } from '../App';

interface SidebarProps {
  showBuildings: boolean;
  showRoads: boolean;
  foliageDensity: number;
  terrainExaggeration: number;
  observers: Observer[];
  activeObserverId: ObserverId;
  onSelectObserver: (id: ObserverId) => void;
  onToggleBuildings: () => void;
  onToggleRoads: () => void;
  onFoliageDensityChange: (val: number) => void;
  onTerrainExaggerationChange: (val: number) => void;
}

const Sidebar: React.FC<SidebarProps> = ({
  showBuildings,
  showRoads,
  foliageDensity,
  terrainExaggeration,
  observers,
  activeObserverId,
  onSelectObserver,
  onToggleBuildings,
  onToggleRoads,
  onFoliageDensityChange,
  onTerrainExaggerationChange
}) => {
  const activeObserver = observers.find(o => o.id === activeObserverId)!;
  const anyActive = observers.some(o => o.isActive);

  const [isViewshedOpen, setIsViewshedOpen] = useState(true);
  const [isLayersOpen, setIsLayersOpen] = useState(true);

  return (
    <div className="sidebar-container">

      {/* Viewshed Panel */}
      <div className="side-panel glass-panel">
        <div 
          className="panel-header" 
          onClick={() => setIsViewshedOpen(!isViewshedOpen)}
          style={{ cursor: 'pointer' }}
        >
          <h3>VIEWSHED</h3>
          {isViewshedOpen ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
        </div>

        {isViewshedOpen && (
          <div className="panel-content">
            <div className="control-row">
            <span className="label">Active:</span>
            <span className="value highlight">{anyActive ? activeObserver.label : 'None'}</span>
          </div>

          <div className="control-row">
            <span className="label">Status</span>
            <div className="toggle-group">
              <span className={activeObserver.isActive ? 'toggle-label highlight' : 'toggle-label'}>
                {activeObserver.isActive ? 'Active' : 'Inactive'}
              </span>
              <div className={activeObserver.isActive ? 'toggle-switch on' : 'toggle-switch'}>
                <div className="toggle-knob"></div>
              </div>
            </div>
          </div>

          {/* Observer Selector */}
          <div className="control-row">
            <span className="label">Source</span>
            <select
              className="dark-select"
              value={activeObserverId}
              onChange={e => onSelectObserver(e.target.value as ObserverId)}
            >
              {observers.map(o => (
                <option key={o.id} value={o.id}>
                  {o.label}{o.isActive ? ' ✓' : ''}
                </option>
              ))}
            </select>
          </div>

          {/* Observer Color Dots */}
          <div className="control-row" style={{ gap: '8px' }}>
            <span className="label" style={{ marginRight: '4px' }}>Observers</span>
            <div style={{ display: 'flex', gap: '6px', alignItems: 'center' }}>
              {observers.map(o => (
                <button
                  key={o.id}
                  title={o.label}
                  onClick={() => onSelectObserver(o.id)}
                  style={{
                    width: o.id === activeObserverId ? 14 : 10,
                    height: o.id === activeObserverId ? 14 : 10,
                    borderRadius: '50%',
                    background: o.isActive ? o.color : 'rgba(255,255,255,0.15)',
                    border: `2px solid ${o.id === activeObserverId ? '#ffffff' : 'transparent'}`,
                    boxShadow: o.isActive ? `0 0 8px ${o.color}` : 'none',
                    cursor: 'pointer',
                    padding: 0,
                    transition: 'all 0.2s'
                  }}
                />
              ))}
            </div>
          </div>

          <div className="control-row">
            <span className="label">Radius</span>
            <span className="value">{activeObserver.radius_km} km</span>
          </div>

          <div className="control-row slider-row">
            <div className="slider-header">
              <span className="label">Range</span>
              <span className="value">0.0km-{activeObserver.radius_km}km</span>
            </div>
            <input type="range" className="dark-slider" min="0" max="100" defaultValue="20" disabled />
          </div>

          <div className="control-row">
            <span className="label">Elevation</span>
            <span className="value">{activeObserver.elevation_m}m</span>
          </div>

          <div className="control-row">
            <span className="label">Coverage</span>
            <span className="value">{activeObserver.coverage_km2} km²</span>
          </div>
        </div>
        )}
      </div>

      {/* Map Layers Panel */}
      <div className="side-panel glass-panel">
        <div 
          className="panel-header"
          onClick={() => setIsLayersOpen(!isLayersOpen)}
          style={{ cursor: 'pointer' }}
        >
          <h3>MAP LAYERS</h3>
          {isLayersOpen ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
        </div>

        {isLayersOpen && (
          <div className="panel-content">
            <p className="sub-label">Inter font</p>

          <div className="control-row slider-row">
            <div className="slider-header">
              <span className="label">Foliage Density</span>
              <span className="value">{foliageDensity}%</span>
            </div>
            <input
              type="range"
              className="dark-slider"
              min="0"
              max="100"
              value={foliageDensity}
              onChange={e => onFoliageDensityChange(parseInt(e.target.value))}
            />
          </div>

          <div className="control-row slider-row">
            <div className="slider-header">
              <span className="label">Terrain Elevation (Z-Scale {terrainExaggeration.toFixed(1)}x)</span>
            </div>
            <input
              type="range"
              className="dark-slider"
              min="0"
              max="50"
              value={terrainExaggeration * 10}
              onChange={e => onTerrainExaggerationChange(parseInt(e.target.value) / 10)}
            />
          </div>

          <div className="control-row">
            <span className="label">3D Buildings</span>
            <div className="toggle-group">
              <span className={showBuildings ? 'toggle-label highlight' : 'toggle-label'}>
                {showBuildings ? 'ON' : 'OFF'}
              </span>
              <div className={showBuildings ? 'toggle-switch on' : 'toggle-switch'} onClick={onToggleBuildings}>
                <div className="toggle-knob"></div>
              </div>
            </div>
          </div>

          <div className="control-row">
            <span className="label">Roads</span>
            <div className="toggle-group">
              <span className={showRoads ? 'toggle-label highlight' : 'toggle-label'}>
                {showRoads ? 'ON' : 'OFF'}
              </span>
              <div className={showRoads ? 'toggle-switch on' : 'toggle-switch'} onClick={onToggleRoads}>
                <div className="toggle-knob"></div>
              </div>
            </div>
          </div>

          {/* Building legend */}
          <div style={{ marginTop: '10px', padding: '8px', background: 'rgba(255,255,255,0.04)', borderRadius: '6px' }}>
            <p className="sub-label" style={{ marginBottom: '6px' }}>Building Heights</p>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
              {[['#1e3a5f', '< 5m', 'Low-rise'], ['#2563eb', '5–10m', 'Mid-rise'], ['#f59e0b', '> 10m', 'Large-complex']].map(([color, range, label]) => (
                <div key={label} style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <div style={{ width: 10, height: 10, borderRadius: 2, background: color, flexShrink: 0 }} />
                  <span style={{ fontSize: '10px', color: '#94a3b8' }}>{range}</span>
                  <span style={{ fontSize: '10px', color: '#64748b' }}>{label}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
        )}
      </div>

    </div>
  );
};

export default Sidebar;
