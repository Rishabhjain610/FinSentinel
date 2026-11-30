from typing import Literal
from pydantic import BaseModel, Field

class CitedClaim(BaseModel):
    claim:str=Field(...,description="Claim text cited in the investigation")
    source:str=Field(...,description="Source of the cited claim")
    section:str=Field(...,description="Section of the source where the claim is found")
    quote:str=Field(...,description="Exact quote from the source supporting the claim")
    
    

class SARReport(BaseModel):
    alert_id:str=Field(...,description="Alert ID associated with the SAR report")
    investigation_summary:str=Field(...,description="Summary of the investigation conducted")
    cited_claims:list[CitedClaim]=Field(...,description="List of cited claims supporting the SAR report")
    recommended_action:Literal["ESCALATE","DISMISS"]=Field(...,description="Recommended action based on the investigation")
    confidence:float=Field(...,ge=0.0,le=1.0,description="Confidence level of the SAR report (0.0 to 1.0)")
    