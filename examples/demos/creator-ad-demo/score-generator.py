import math, wave
from pathlib import Path
import numpy as np
sr=48000; dur=32.0; n=round(sr*dur); t=np.arange(n,dtype=np.float64)/sr; rng=np.random.default_rng(20261217)
def hz(m): return 440.0*2**((m-69)/12)
pad=np.zeros((n,2),dtype=np.float64); piano=np.zeros((n,2),dtype=np.float64); bass=np.zeros(n,dtype=np.float64)
# Original slow D-major progression: D | Bm | G | A | D, 2 bars each at 100 bpm
prog=[
 (38,[50,57,62,66,69],[62,69,66,74,69,74,78,74]),
 (45,[45,52,57,61,64],[57,64,61,69,64,69,73,69]),
 (47,[47,54,59,62,66],[59,66,62,71,66,71,74,71]),
 (43,[43,50,55,59,62],[55,62,59,67,62,67,71,67]),
 (38,[50,57,62,66,69],[62,69,66,74,69,74,78,74]),
 (45,[45,52,57,61,64],[57,64,61,69,64,69,73,69]),
 (38,[50,57,62,66,69],[62,69,66,74,69,74,78,74]),
]
beat=60/100; chord_len=8*beat; start=0.0
def add_pad(chord,start):
 global pad
 if start>=dur: return
 length=chord_len+1.8; s=int(start*sr); e=min(n,s+int(length*sr)); tt=np.arange(e-s)/sr; env=np.ones(e-s)
 a=int(0.7*sr); r=int(1.5*sr); a=min(a,e-s); r=min(r,e-s); env[:a]=0.5-0.5*np.cos(np.pi*np.arange(a)/a); env[-r:]*=0.5+0.5*np.cos(np.pi*np.arange(r)/r)
 for j,m in enumerate(chord):
  f=hz(m); amp=(0.33 if j==0 else 0.17)/(1+0.12*j); dets=[-0.0022,0.0018] if j else [-0.0013,0.0,0.0014]
  for k,d in enumerate(dets):
   ff=f*(1+d); slow=0.78+0.22*np.sin(2*np.pi*(0.11+0.017*j)*tt+1.7*j+k); phase=2*np.pi*ff*tt+0.4*j
   sig=(np.sin(phase)+0.22*np.sin(2*phase+0.3)+0.08*np.sin(3*phase+0.7))*slow
   pan=(-0.65+0.3*j+0.06*k) if k%2==0 else (0.65-0.25*j-0.05*k); pan=float(np.clip(pan,-.8,.8)); gl=math.cos((pan+1)*math.pi/4); gr=math.sin((pan+1)*math.pi/4); v=amp*env*sig
   pad[s:e,0]+=v*gl; pad[s:e,1]+=v*gr
def add_note(m,at,vel,dur=3.2,pan=0.0):
 global piano
 if at>=dur: return
 f=hz(m); s=int(at*sr); e=min(n,s+int(dur*sr)); tt=np.arange(e-s)/sr
 sig=np.zeros(e-s); B=0.00018
 for h in range(1,8):
  fh=f*h*(1+B*h*h); dec=np.exp(-tt*(1.15+0.52*h)); amp=(1.0/(h**1.55))*dec; sig+=amp*np.sin(2*np.pi*fh*tt+0.11*h)*(0.94+0.06*np.cos(2*np.pi*4.3*tt))
 att=np.minimum(1,tt/0.012); sig*=att*vel; L=math.cos((pan+1)*math.pi/4); R=math.sin((pan+1)*math.pi/4); piano[s:e,0]+=sig*L; piano[s:e,1]+=sig*R
def add_bass(m,st):
 global bass
 s=int(st*sr); e=min(n,s+int(chord_len*sr)); tt=np.arange(e-s)/sr; env=np.sin(np.pi*np.clip(tt/(chord_len),0,1))**0.55; f=hz(m); sig=(np.sin(2*np.pi*f*tt)+0.12*np.sin(2*np.pi*2*f*tt))*0.19*env; bass[s:e]+=sig
for ci in range(7):
 root,padnotes,melody=prog[ci % len(prog)]
 st=ci*chord_len; add_pad(padnotes,st); add_bass(root,st)
 for k,m in enumerate(melody):
  vel=(0.33 if k%2==0 else 0.25)*(0.93+0.07*rng.random()); pan=(-.22 if k%2==0 else .28); add_note(m,st+k*beat,vel,dur=3.5,pan=pan)
# gentle high shimmer for lift near final cadence, original additive
for at,m,v in [(st+6*beat,86,0.12),(st+7*beat,81,0.10)]: add_note(m,at,v,dur=2.2,pan=0.1)
def reverb(x,seed=1):
 rng2=np.random.default_rng(seed); L=int(2.4*sr); tt=np.arange(L)/sr; ir=rng2.normal(0,1,L)*np.exp(-tt*2.45); ir[:int(.012*sr)]*=np.linspace(0,1,int(.012*sr)); ir/=np.sqrt(np.sum(ir**2)); size=1<<int(np.ceil(np.log2(len(x)+L-1))); y=np.fft.irfft(np.fft.rfft(x,size)*np.fft.rfft(ir,size),size)[:len(x)]; return y
wet=np.column_stack([reverb(pad[:,0]+0.65*piano[:,0],11),reverb(pad[:,1]+0.65*piano[:,1],29)])
mix=pad*0.20+piano*0.35+np.column_stack([bass,bass])*0.45+wet*0.16
# subtle airy noise lift, decorrelated stereo, very low
for c in range(2):
 noise=rng.normal(0,1,n); noise=noise-np.convolve(noise,np.ones(48)/48,'same'); mix[:,c]+=noise*0.00055
fade_in=int(.25*sr); mix[:fade_in]*=np.linspace(0,1,fade_in)[:,None]**1.5; fade_out=int(1.25*sr); mix[-fade_out:]*=0.5+0.5*np.cos(np.pi*np.arange(fade_out)/fade_out)[:,None]
mix-=mix.mean(axis=0,keepdims=True); peak=np.max(np.abs(mix)); mix=mix/peak*0.68
# 24-bit PCM stereo
out=np.clip(mix,-1,1); ints=np.round(out*(2**23-1)).astype('<i4'); bytes24=ints.reshape(-1).view(np.uint8).reshape(-1,4)[:,:3].tobytes(); path='/tmp/ad-audio/music_raw.wav'
with wave.open(path,'wb') as w: w.setnchannels(2); w.setsampwidth(3); w.setframerate(sr); w.writeframes(bytes24)
print('wrote',path,'seconds',dur,'peak',round(float(np.max(np.abs(mix))),3),'rms',round(float(np.sqrt(np.mean(mix**2))),4))