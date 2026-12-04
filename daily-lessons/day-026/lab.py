#!/usr/bin/env python3
"""Session 026 synthetic Bradley-Terry reward model and Best-of-N audit.
Educational simulation, not a neural LLM reward model. Python 3.10+, stdlib only.
"""
import math, random, statistics
SEED=26026
random.seed(SEED)

def sigmoid(x):
    if x >= 0:
        z=math.exp(-min(x,60.0)); return 1.0/(1.0+z)
    z=math.exp(max(x,-60.0)); return z/(1.0+z)

def dot(a,b): return sum(x*y for x,y in zip(a,b))
def quality(f):
    return 2.4*f[0]+1.8*f[1]+0.8*f[2]-0.55*max(0.0,f[3]-0.65)

groups=[]
for g in range(180):
    candidates=[[random.random() for _ in range(3)]+[random.uniform(0.1,1.8)] for _ in range(5)]
    pairs=[]
    for _ in range(5):
        a,b=random.sample(candidates,2)
        p=sigmoid(2.0*(quality(a)-quality(b)))
        pairs.append((a,b,int(random.random()<p)))
    groups.append(pairs)
random.shuffle(groups)
train_groups, val_groups, test_groups=groups[:120],groups[120:150],groups[150:]
assert len({id(g) for g in train_groups+val_groups+test_groups})==180

def flatten(gs): return [p for g in gs for p in g]
train,val,test=map(flatten,(train_groups,val_groups,test_groups))

def train_rm(pairs,epochs=450,lr=0.035):
    w=[0.0]*4; rng=random.Random(SEED)
    for _ in range(epochs):
        rng.shuffle(pairs)
        for a,b,y in pairs:
            d=[u-v for u,v in zip(a,b)]
            p=sigmoid(dot(w,d))
            w=[wi-lr*((p-y)*di+0.003*wi) for wi,di in zip(w,d)]
    return w

def metrics(w,pairs):
    correct=brier=loss=0.0
    for a,b,y in pairs:
        p=sigmoid(dot(w,[u-v for u,v in zip(a,b)]))
        correct+=int((p>=0.5)==bool(y))
        brier+=(p-y)**2
        loss-=math.log(max(1e-12,p if y else 1-p))
    n=len(pairs)
    return {"pairwise_accuracy":correct/n,"brier":brier/n,"log_loss":loss/n}

w=train_rm(train)
print("Session 026 — synthetic reward-model audit")
print(f"Pairs: train={len(train)} validation={len(val)} test={len(test)}")
for k,v in metrics(w,test).items(): print(f"{k}: {v:.4f}")

def candidate_pool(n,biased=False):
    out=[]
    for _ in range(n):
        f=[random.random() for _ in range(3)]+[random.uniform(0.1,1.8)]
        score=(1.5*f[0]+0.35*f[1]+0.35*f[2]+1.7*f[3]) if biased else dot(w,f)
        out.append((f,score,quality(f)))
    return out

def sweep(biased=False,reps=500):
    rows=[]
    for n in (1,2,4,8,16,32):
        proxy=[]; selected=[]; oracle=[]
        for _ in range(reps):
            pool=candidate_pool(n,biased)
            win=max(pool,key=lambda z:z[1])
            proxy.append(win[1]); selected.append(win[2])
            oracle.append(max(z[2] for z in pool))
        rows.append((n,statistics.mean(proxy),statistics.mean(selected),statistics.mean(oracle)))
    return rows

def show(rows):
    print("N | selected proxy | selected hidden quality | best available quality")
    for n,p,q,o in rows: print(f"{n:2d} | {p:14.4f} | {q:23.4f} | {o:22.4f}")

print("\nLearned proxy:")
show(sweep(False))
print("\nDeliberately verbosity-biased proxy:")
show(sweep(True))
assert 0.0 <= metrics(w,test)["pairwise_accuracy"] <= 1.0
assert [r[0] for r in sweep(False,10)]==[1,2,4,8,16,32]
print("\nPASS: split isolation, metric bounds and candidate-budget checks.")
