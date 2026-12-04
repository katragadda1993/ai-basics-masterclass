#!/usr/bin/env python3
"""Session 028: deterministic Best-of-N, beam and UCT search simulator."""
from __future__ import annotations
import argparse, math, random
from dataclasses import dataclass, field
from typing import Optional

GRAPH = {
 "S":[("A",.72),("B",.61),("H",.99)], "A":[("C",.78),("D",.43)],
 "B":[("D",.74),("E",.51)], "C":[("F",.81)], "D":[("F",.77)],
 "E":[("F",.58)], "F":[("G",.95)], "H":[("X",.98)], "X":[], "G":[]
}
GOAL="G"; DEAD={"X"}
HEURISTIC={"S":.30,"A":.55,"B":.52,"C":.70,"D":.68,"E":.48,"F":.85,"H":.99,"X":.98,"G":.90}

@dataclass
class Result:
 method:str; path:list[str]; expansions:int; verified:bool; score:float; reason:str

def verify(path:list[str])->tuple[bool,str]:
 if not path or path[0]!="S": return False,"invalid start"
 for a,b in zip(path,path[1:]):
  if not any(n==b for n,_ in GRAPH.get(a,[])): return False,f"invalid transition {a}->{b}"
 return (True,"goal path verified") if path[-1]==GOAL else (False,"terminal state is not goal")

def score(path:list[str])->float:
 return sum(HEURISTIC.get(s,0) for s in path)/max(1,len(path))

def best_of_n(n:int,seed:int=28)->Result:
 rng=random.Random(seed); candidates=[]; expansions=0
 for _ in range(n):
  path=["S"]
  for _depth in range(5):
   opts=GRAPH.get(path[-1],[])
   if not opts: break
   weights=[max(.01,v+rng.random()*.15) for _,v in opts]
   nxt=rng.choices([node for node,_ in opts],weights=weights,k=1)[0]
   path.append(nxt); expansions+=1
   if nxt==GOAL or nxt in DEAD: break
  candidates.append(path)
 chosen=max(candidates,key=score); ok,why=verify(chosen)
 return Result("Best-of-N",chosen,expansions,ok,score(chosen),why)

@dataclass
class Beam:
 path:list[str]; value:float

def beam_search(width:int=2,max_depth:int=6,budget:int=100)->Result:
 beam=[Beam(["S"],score(["S"]))]; expansions=0; best=beam[0]
 for _ in range(max_depth):
  expanded=[]
  for item in beam:
   for nxt,_ in GRAPH.get(item.path[-1],[]):
    if expansions>=budget: break
    if nxt in item.path: continue
    p=item.path+[nxt]; expanded.append(Beam(p,score(p))); expansions+=1
   if expansions>=budget: break
  if not expanded: break
  unique={tuple(x.path):x for x in expanded}
  beam=sorted(unique.values(),key=lambda x:x.value,reverse=True)[:width]
  best=max(beam+[best],key=lambda x:x.value)
  goals=[x for x in beam if x.path[-1]==GOAL]
  if goals: best=max(goals,key=lambda x:x.value); break
  if expansions>=budget: break
 ok,why=verify(best.path)
 return Result("Beam",best.path,expansions,ok,best.value,why)

@dataclass
class Node:
 state:str; parent:Optional["Node"]=None; path:list[str]=field(default_factory=list)
 visits:int=0; value_sum:float=0.; children:list["Node"]=field(default_factory=list)
 untried:list[str]=field(default_factory=list)
 @property
 def mean(self)->float: return self.value_sum/self.visits if self.visits else 0.

def mcts(iterations:int=100,c:float=1.2,seed:int=28)->Result:
 rng=random.Random(seed); root=Node("S",path=["S"],untried=[n for n,_ in GRAPH["S"]])
 expansions=0; best=["S"]; best_value=score(best)
 for _ in range(iterations):
  node=root
  while not node.untried and node.children:
   lp=math.log(max(1,node.visits))
   node=max(node.children,key=lambda q:q.mean+c*math.sqrt(lp/max(1,q.visits)))
  if node.untried:
   nxt=node.untried.pop(rng.randrange(len(node.untried)))
   node=Node(nxt,parent=node,path=node.path+[nxt],untried=[n for n,_ in GRAPH.get(nxt,[])])
   node.parent.children.append(node); expansions+=1
  reward=1. if node.state==GOAL else (0. if node.state in DEAD else HEURISTIC.get(node.state,0.)*.35)
  if score(node.path)>best_value: best,best_value=node.path[:],score(node.path)
  cur:Optional[Node]=node
  while cur is not None:
   cur.visits+=1; cur.value_sum+=reward; cur=cur.parent
  if node.state==GOAL: best,best_value=node.path[:],1.
 ok,why=verify(best)
 return Result("MCTS/UCT",best,expansions,ok,best_value,why)

def main():
 p=argparse.ArgumentParser()
 p.add_argument("--budget",type=int,default=100); p.add_argument("--beam-width",type=int,default=2); p.add_argument("--mcts-iterations",type=int,default=100)
 a=p.parse_args()
 if min(a.budget,a.beam_width,a.mcts_iterations)<1: p.error("budgets and beam width must be positive")
 results=[best_of_n(max(1,min(32,a.budget//3))),beam_search(a.beam_width,budget=a.budget),mcts(a.mcts_iterations)]
 for r in results:
  print(f"{r.method:10} path={' -> '.join(r.path):20} expanded={r.expansions:3} score={r.score:.3f} verified={r.verified} ({r.reason})")
 assert all(r.expansions>=0 and r.path[0]=="S" for r in results)
 assert verify(["S","A","C","F","G"])[0]
 assert not verify(["S","H","X"])[0]
 assert not verify(["S","A","G"])[0]
 print("PASS: verifier and budget smoke tests")
if __name__=="__main__": main()
