"""Four-environment promotion model: dev -> preprod -> prod, DR standby."""
from dataclasses import dataclass
from .rules import Thresholds
@dataclass(frozen=True)
class Environment:
    name:str; namespace:str; replicas:int; canary_steps:tuple; auto_promote:bool; thresholds:Thresholds
ENVIRONMENTS={
 "dev":Environment("dev","checkout-dev",1,(50,100),True,Thresholds(5,10,1500,3000,90)),
 "preprod":Environment("preprod","checkout-preprod",2,(25,50,100),False,Thresholds(3,7,1000,2500,88)),
 "prod":Environment("prod","checkout-prod",4,(10,25,50,100),False,Thresholds(2,5,800,2000,85)),
 "dr":Environment("dr","checkout-dr",2,(10,50,100),False,Thresholds(2,5,800,2000,85)),
}
PROMOTION_ORDER=["dev","preprod","prod"]  # dr is manual failover, never auto-promoted
def get_environment(name):
    try: return ENVIRONMENTS[name.lower()]
    except KeyError: raise ValueError(f"unknown environment {name}; choose {list(ENVIRONMENTS)}")
