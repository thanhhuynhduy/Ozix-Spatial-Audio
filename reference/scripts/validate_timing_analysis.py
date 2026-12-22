"""Synthetic sensitivity checks for the timing diagnostic, without audio I/O."""
from investigate_repeatability import np,fraction_fit,write_json,ROOT

def signal(t):
    a=sum(np.sin(2*np.pi*f*t+phase) for f,phase in [(997,.1),(2167,.8),(7211,1.7)])
    b=sum(np.cos(2*np.pi*f*t+phase) for f,phase in [(1297,.3),(3167,.6),(6211,1.2)])
    return np.column_stack((a,b))

def main():
    window=np.hanning(16384)[:,None]
    t=np.arange(16384)/48000
    fixed,_=fraction_fit(signal(t-.25/48000)*window,signal(t)*window)
    assert abs(fixed['delay_frames']-.25)<.001
    times=np.array([.5,1.5,2.5,3.5]);delays=[]
    for start in times:
        t=start+np.arange(16384)/48000
        fit,_=fraction_fit(signal(t*(1-2e-6))*window,signal(t)*window)
        delays.append(fit['delay_frames'])
    slope=float(np.polyfit(times,delays,1)[0]);ppm=slope/48000*1e6
    assert abs(ppm-2)<.05
    out={'known_fixed_delay':.25,'recovered_fixed_delay':fixed['delay_frames'],
        'known_drift_ppm':2,'recovered_drift_ppm':ppm,'local_delays':delays,
        'scope':'Sensitivity validation on tapered synthetic multitone; not a hardware clock calibration.'}
    write_json(ROOT/'timing-analysis-validation.json',out);print(out)

if __name__=='__main__':main()
