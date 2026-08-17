import React from 'react';
import './IconBar.css';
import { Grid, Sliders, Edit3, Folder, Settings, Shield } from 'lucide-react';

const IconBar: React.FC = () => {
  return (
    <div className="icon-bar">
      <div className="icon-group">
        <button className="icon-btn active">
          <Grid size={20} />
        </button>
        <button className="icon-btn">
          <Sliders size={20} />
        </button>
        <button className="icon-btn">
          <Shield size={20} />
        </button>
        <button className="icon-btn">
          <Edit3 size={20} />
        </button>
        <button className="icon-btn">
          <Folder size={20} />
        </button>
        <button className="icon-btn">
          <Settings size={20} />
        </button>
      </div>
      
      <div className="icon-group-bottom">
        <button className="icon-btn">
          <Settings size={20} />
        </button>
      </div>
    </div>
  );
};

export default IconBar;

