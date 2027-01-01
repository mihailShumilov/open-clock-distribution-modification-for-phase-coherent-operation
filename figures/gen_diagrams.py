# SPDX-License-Identifier: MIT
"""Block and bench diagrams. Run from any directory."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Arc, FancyBboxPatch, FancyArrowPatch
OUT=str(Path(__file__).resolve().parent)+"/"
BLUE="#1f77b4"; RED="#d62728"; GREY="#555"; GREEN="#2a8a3e"; BOX="#eef3fb"; BOXE="#3b6fb0"

def box(ax,x,y,w,h,txt,fc=BOX,ec=BOXE,fs=9,bold=False):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.02,rounding_size=0.06",
        fc=fc,ec=ec,lw=1.4))
    ax.text(x+w/2,y+h/2,txt,ha="center",va="center",fontsize=fs,fontweight="bold" if bold else "normal")
def arr(ax,x1,y1,x2,y2,c=GREY,ls="-",lw=1.6):
    ax.add_patch(FancyArrowPatch((x1,y1),(x2,y2),arrowstyle="-|>",mutation_scale=12,color=c,lw=lw,ls=ls,
        shrinkA=0,shrinkB=0))
def ant(ax,x,y):
    ax.plot([x,x],[y,y+0.25],color=GREY,lw=1.4)
    ax.plot([x-0.12,x,x+0.12],[y+0.45,y+0.25,y+0.45],color=GREY,lw=1.4)

def line(ax,pts,c,ls="-",lw=1.6):
    ax.plot([p[0] for p in pts],[p[1] for p in pts],color=c,ls=ls,lw=lw,solid_joinstyle="miter")

# ============ Fig 1: block diagram (stock vs shared) ============
fig,(a1,a2)=plt.subplots(1,2,figsize=(10,4.6))
for ax in (a1,a2):
    ax.set_xlim(0,6); ax.set_ylim(0.3,6); ax.axis("off")
    for x in (0.7,3.3):
        ant(ax,x+1.55,4.4)
        arr(ax,x+1.0,3.4,x+1.0,2.4)
    ax.text(1.85,2.9,"USB",fontsize=8,color=GREY,va="center")
# (a) baseline
a1.set_title("(a) Stock: independent oscillators",fontsize=11,fontweight="bold")
box(a1,0.7,3.4,2.0,1.0,"RTL-SDR #1\nown 28.8 MHz crystal",fs=8.5)
box(a1,3.3,3.4,2.0,1.0,"RTL-SDR #2\nown 28.8 MHz crystal",fs=8.5)
box(a1,0.7,1.5,4.6,0.9,"Host (Raspberry Pi)\nUSB capture")
a1.text(3.0,0.85,"independent oscillators: the phase\nbetween the channels rotates",ha="center",va="center",
        fontsize=8.5,color=RED,style="italic")
# (b) shared
a2.set_title("(b) Modified: shared reference clock",fontsize=11,fontweight="bold")
box(a2,0.7,3.4,2.0,1.0,"RTL-SDR #1\nclock injected",fs=8.5)
box(a2,3.3,3.4,2.0,1.0,"RTL-SDR #2\nclock injected",fs=8.5)
box(a2,0.7,5.25,2.0,0.6,"Si5351A  28.8 MHz",fc="#eaf6ea",ec=GREEN,fs=8.5)
arr(a2,1.2,5.25,1.2,4.4,c=GREEN)
line(a2,[(2.7,5.55),(3.8,5.55),(3.8,4.6)],GREEN); arr(a2,3.8,4.9,3.8,4.4,c=GREEN)
a2.text(3.95,5.55,"CLK0 to both receivers",fontsize=8,color=GREEN,va="center")
box(a2,0.7,1.5,4.6,0.9,"Host (Raspberry Pi)\nclock programming and USB capture")
a2.text(3.0,0.85,"common frequency reference;\nstart time and phase still need calibration",ha="center",va="center",
        fontsize=8.5,color=GREEN,style="italic")
fig.tight_layout(); fig.savefig(OUT+"fig_block_diagram.png",dpi=200); print("block ok")

# ============ Bench setup ============
fig,ax=plt.subplots(figsize=(9,4.9)); ax.set_xlim(0.2,12.2); ax.set_ylim(0.2,6.7); ax.axis("off")
box(ax,0.5,0.5,11.4,0.9,"Raspberry Pi 5",fc="#f0f0f0",ec=GREY,bold=True)
# receivers, antennas, USB
for x,name in ((3.5,"RTL-SDR #3\n(SN 1002)"),(6.3,"RTL-SDR #4\n(SN 1003)")):
    box(ax,x,2.9,2.0,1.1,name)
    ant(ax,x+1.55,4.0)
    arr(ax,x+1.0,2.9,x+1.0,1.42)
    ax.text(x+1.12,2.15,"USB",fontsize=8,color=GREY,va="center")
# clock board: CLK0 to both receivers in parallel
box(ax,0.5,5.1,2.3,1.1,"Si5351A #1\n28.8 MHz clock",fc="#eaf6ea",ec=GREEN)
line(ax,[(2.82,5.65),(6.75,5.65),(6.75,4.3)],GREEN); line(ax,[(3.95,5.65),(3.95,4.3)],GREEN)
ax.plot([3.95],[5.65],"o",color=GREEN,ms=5)
arr(ax,3.95,4.5,3.95,4.02,c=GREEN); arr(ax,6.75,4.5,6.75,4.02,c=GREEN)
ax.text(5.35,5.85,"CLK0 to both receivers",fontsize=8.5,color=GREEN,ha="center")
arr(ax,1.3,1.42,1.3,5.08,c=GREEN,ls=":"); ax.text(1.42,3.3,"I2C\n(programming)",fontsize=8,color=GREEN,va="center")
# test-tone board
box(ax,9.6,2.9,2.3,1.1,"Si5351A #2\n100 MHz test tone",fc="#fdeaea",ec=RED)
ax.plot([10.0,10.0],[4.0,4.25],color=RED,lw=1.4)
ax.plot([9.88,10.0,10.12],[4.45,4.25,4.45],color=RED,lw=1.4)
for r in (0.9,1.5,2.1):
    ax.add_patch(Arc((10.0,4.4),r,r,theta1=140,theta2=220,color=RED,lw=1.2,ls=":"))
ax.text(9.5,5.25,"radiated over a short air path",fontsize=8.5,color=RED,ha="center",style="italic")
arr(ax,10.75,1.42,10.75,2.88,c=RED,ls=":"); ax.text(10.87,2.15,"I2C\n(programming)",fontsize=8,color=RED,va="center")
fig.tight_layout(); fig.savefig(OUT+"fig_bench_setup.png",dpi=200); print("bench ok")
