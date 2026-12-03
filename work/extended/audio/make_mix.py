"""Rebuild the 24-second location-sound and music stems at unity summing gain.

Requires FFmpeg (with libsoxr), NumPy and SciPy. Input media and URL/rights
records are under sources. No source file is modified.
"""
from pathlib import Path
import hashlib
import json
import re
import shutil
import subprocess
import numpy as np
from scipy import signal

HERE=Path(__file__).resolve().parent
FFMPEG=shutil.which('ffmpeg')
RATE=48000
N=RATE*24
T=np.arange(N)/RATE

def decode(name):
    args=[FFMPEG,'-v','error','-i',str(HERE/'sources'/name),'-af','aresample=48000:resampler=soxr:precision=28',
          '-ar',str(RATE),'-ac','2','-f','f32le','-']
    return np.frombuffer(subprocess.check_output(args),dtype='<f4').reshape(-1,2).astype('f8')

def shaped(time,points):
    times=np.asarray([a for a,b in points]);values=np.asarray([b for a,b in points])
    i=np.clip(np.searchsorted(times,time,side='right')-1,0,len(times)-2)
    u=np.clip((time-times[i])/(times[i+1]-times[i]),0,1)
    u=u*u*(3-2*u)
    return values[i]+(values[i+1]-values[i])*u

def gain(db):return np.power(10.,np.asarray(db)/20.)

def meter(y):
    args=[FFMPEG,'-hide_banner','-v','info','-f','f32le','-ar',str(RATE),'-ac','2','-i','-',
          '-af','loudnorm=I=-21:LRA=7:TP=-1:print_format=json','-f','null','-']
    out=subprocess.run(args,input=np.asarray(y,dtype='<f4').tobytes(),stderr=subprocess.PIPE,stdout=subprocess.DEVNULL,check=True)
    results=json.loads(re.findall(r'\{[^{}]+\}',out.stderr.decode())[-1])
    return {k:float(results['input_'+k]) for k in ('i','tp','lra')}

def normalize(y,target):
    measured=meter(y)
    db=target-measured['i']
    return y*gain(db),db

def integer24(y):return np.rint(np.asarray(y)*8388608).clip(-8388608,8388607).astype('i4')

def write24(name,values):
    # s32 to packed s24, with the bottom eight input bits explicitly zero.
    data=np.asarray(values<<8,dtype='<i4')
    subprocess.run([FFMPEG,'-y','-v','error','-f','s32le','-ar',str(RATE),'-ac','2','-i','-',
                    '-map_metadata','-1','-c:a','pcm_s24le',str(HERE/name)],input=data.tobytes(),check=True)

def checksum(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    raw=decode('brighton.mp3');start=int(6.10*RATE);sea=raw[start:start+N].copy()
    assert sea.shape==(N,2)
    # Remove only subsonic movement. Split the upper band to soften distant shots.
    sea=signal.sosfilt(signal.butter(2,30,fs=RATE,btype='highpass',output='sos'),sea,axis=0)
    brighter=signal.sosfiltfilt(signal.butter(2,2450,fs=RATE,btype='highpass',output='sos'),sea,axis=0)
    perspective=shaped(T,[(0,-2.7),(3.9,-2.4),(5.55,0),(7.7,0),(9.2,-3.7),(11.7,-3.7),
        (13.35,-.25),(15.7,-.2),(17.4,-2.5),(19.7,-2.5),(21.6,-3.65),(24,-3.65)])
    sea+=(gain(perspective)-1)[:,None]*brighter
    level=shaped(T,[(0,-1.6),(3.8,-1.3),(5.55,.9),(7.8,.8),(9.3,-2.4),(11.8,-2.4),
        (13.2,.8),(15.8,.6),(17.6,-1.8),(19.9,-1.6),(21.6,-2.55),(24,-2.55)])
    sea*=gain(level)[:,None]
    fade=shaped(T,[(0,0),(.38,1),(22.65,1),(24,0)])
    sea*=fade[:,None]
    sea,sg=normalize(sea,-21.1)

    raw=decode('cylinders-06.m4a');entry=round(.40*RATE);start=round(81.10*RATE)
    mus=np.zeros((N,2));mus[entry:]=raw[start:start+N-entry]
    # Preserve the recorded decay, including the final unforced chord at the sunset cut.
    # Slight dips at the waterline and groynes leave the bright pebble backwash audible.
    level=shaped(T,[(0,-.5),(3.7,-.4),(5.55,-1.75),(7.5,-1.5),(9.15,-1.50),(11.55,-1.50),
        (13.3,-.95),(15.7,-.8),(17.4,-.1),(19.55,-.1),(20.9,.95),(23.9,.8)])
    fade=shaped(T,[(0,0),(.4,0),(1.35,1),(22.9,1),(24,0)])
    mus*=gain(level)[:,None]*fade[:,None]
    mus,mg=normalize(mus,-27.8)

    si,mi=integer24(sea),integer24(mus);all_samples=si.astype('i8')+mi
    assert np.abs(all_samples).max()<8388607
    mix=all_samples/8388608.
    for name,v in [('sea.wav',si),('music.wav',mi),('mix.wav',all_samples.astype('i4'))]:write24(name,v)
    cuts=[(0,5),(5,8.5),(8.5,12.5),(12.5,16.5),(16.5,20.5),(20.5,24)]
    info={'sample_rate_hz':RATE,'channels':2,'bits':24,'duration_s':24,'samples_per_channel':N,
        'sea_source_offset_s':6.1,'music_source_offset_s':81.1,'music_timeline_entry_s':.4,
        'static_post_gain_db':{'sea':sg,'music':mg},'loudness_units':{'i':'LUFS integrated','tp':'dBTP true peak','lra':'loudness range LU'},
        'stems':{n:{**meter(v),'sha256':checksum(HERE/(n+'.wav'))} for n,v in [('sea',sea),('music',mus),('mix',mix)]},
        'cuts':[{'start_s':a,'end_s':b,'sea_lufs':meter(sea[int(a*RATE):int(b*RATE)])['i'],
                 'music_lufs':meter(mus[int(a*RATE):int(b*RATE)])['i'],'mix_lufs':meter(mix[int(a*RATE):int(b*RATE)])['i']} for a,b in cuts],
        'source_files':{n:checksum(HERE/'sources'/n) for n in ['cylinders-06.m4a','brighton.mp3']}}
    print(json.dumps(info,indent=2))
    (HERE/'measured.json').write_text(json.dumps(info,indent=2),encoding='utf8')

if __name__=='__main__':main()
