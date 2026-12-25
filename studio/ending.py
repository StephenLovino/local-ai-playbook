"""Ending pitch per take: last voiced stretch vs the take's own median (semitones). Statements should end low and falling."""
import sys,glob,os,numpy as np,soundfile as sf
def track(y,sr):
    x=np.interp(np.arange(0,len(y)/sr,1/16000),np.arange(len(y))/sr,np.convolve(y,np.ones(3)/3,"same"));N=1024
    F=np.lib.stride_tricks.sliding_window_view(x,N)[::80];F=F-F.mean(1,keepdims=True);w=np.hanning(N)
    ac=np.fft.irfft(abs(np.fft.rfft(F*w,2*N))**2)[:,:N];ww=np.fft.irfft(abs(np.fft.rfft(w,2*N))**2)[:N]
    r=ac/(ac[:,:1]+1e-12)/(ww/ww[0]+1e-6);k=r[:,53:266].argmax(1)+53;e=(F**2).mean(1)
    ok=(r[np.arange(len(r)),k]>.55)&(e>np.percentile(e,95)*.003);hz=16000/k
    med=np.median(hz[ok]);st=12*np.log2(hz/med);ok&=abs(st)<11   # drop octave slips
    return np.arange(len(hz))*.005+.032,st,ok,med
def ending(y,sr):
    t,st,ok,med=track(y,sr);T=t[ok];P=st[ok]
    m=T>T[-1]-.45;T2,P2=T[m],P[m];n=max(3,len(P2)//3)
    a,b=np.median(P2[:n]),np.median(P2[-n:]);return med,b,b-a
if __name__=="__main__":
    for f in sys.argv[1:]:
        y,sr=sf.read(f);med,end,mv=ending(y,sr)
        print("%-8s median %3.0f Hz  end %+5.1f st  move %+5.1f st  %s"%(os.path.basename(f)[:-4],med,end,mv,"RISES" if mv>1 or end>2 else "falls" if end<-1 and mv<.5 else "flat"))
