import { Camera, CameraOff } from 'lucide-react'

/** Video preview + status, shared by Face and Multimodal pages. */
export default function CameraPanel({ camera, title = 'Live Camera', subtitle = 'Position your face in the frame', snapshot, children }) {
  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <h3>{title}</h3>
          <p>{subtitle}</p>
        </div>
        <span className={`status-pill ${camera.active ? 'on' : ''}`}>{camera.active ? 'Camera active' : 'Camera off'}</span>
      </div>
      <div className="camera-preview">
        <video ref={camera.videoRef} autoPlay muted playsInline hidden={!camera.active} aria-label="Camera preview" />
        {!camera.active && (
          <div className="camera-placeholder">
            <CameraOff size={44} />
            <p>Camera preview will appear here</p>
          </div>
        )}
        {snapshot && <img className="snapshot" src={snapshot} alt="Captured face" />}
      </div>
      <div className="btn-row">
        {!camera.active ? (
          <button className="btn btn-primary" onClick={camera.start}><Camera size={17} /> Start camera</button>
        ) : (
          <>
            {children}
            <button className="btn btn-ghost" onClick={camera.stop}><CameraOff size={17} /> Stop camera</button>
          </>
        )}
      </div>
    </div>
  )
}
