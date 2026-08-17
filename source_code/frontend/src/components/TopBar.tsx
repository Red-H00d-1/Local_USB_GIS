import React from 'react';
import './TopBar.css';
import { Map, Layers, Activity, AlertTriangle, User, Ruler, Download } from 'lucide-react';

interface TopBarProps {
  isMeasuring: boolean;
  onToggleMeasure: () => void;
  onExportScreenshot: () => void;
}

const TopBar: React.FC<TopBarProps> = ({ isMeasuring, onToggleMeasure, onExportScreenshot }) => {
  return (
    <div className="top-bar">
      <div className="top-bar-left">
        <div className="hamburger">
          <span></span>
          <span></span>
          <span></span>
        </div>
        <div className="logo-text">TACTICAL GIS <span className="version">- v4.2</span></div>
      </div>
      
      <div className="top-bar-center">
        <button className="nav-btn">
          <Map size={18} />
          <span>Map Tools</span>
        </button>
        <button className="nav-btn">
          <Layers size={18} />
          <span>Layers</span>
        </button>
        <button className="nav-btn active">
          <Activity size={18} />
          <div className="nav-btn-text">
            <span>Analysis</span>
            <span className="sub-text">Viewshed Active</span>
          </div>
        </button>
        <button className="nav-btn">
          <AlertTriangle size={18} />
          <span>Alerts</span>
          <div className="notification-dot"></div>
        </button>
        <button className="nav-btn" onClick={onToggleMeasure} style={{ color: isMeasuring ? '#22d3ee' : undefined, borderBottom: isMeasuring ? '2px solid #22d3ee' : undefined }}>
          <Ruler size={18} />
          <span>Measure</span>
        </button>
        <button className="nav-btn" onClick={onExportScreenshot}>
          <Download size={18} />
          <span>Export PNG</span>
        </button>
        <button className="nav-btn">
          <User size={18} />
          <span>Profile</span>
        </button>
      </div>

      <div className="top-bar-right">
        <div className="logo-shield">
          <span>TACTICAL</span> <span className="highlight">GIS</span>
        </div>
        <div className="avatar">
          <img src="https://i.pravatar.cc/150?u=a042581f4e29026704d" alt="Profile" />
        </div>
      </div>
    </div>
  );
};

export default TopBar;

