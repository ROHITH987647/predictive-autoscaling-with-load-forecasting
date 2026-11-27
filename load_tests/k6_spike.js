import http from "k6/http"; import {check} from "k6";
export const options={scenarios:{spike:{executor:"ramping-arrival-rate",startRate:2,timeUnit:"1s",preAllocatedVUs:30,maxVUs:250,stages:[{duration:"60s",target:5},{duration:"45s",target:50},{duration:"45s",target:100},{duration:"60s",target:15},{duration:"60s",target:5},{duration:"30s",target:0}]}},thresholds:{http_req_failed:["rate<0.10"]}};
export default function(){let u=20+Math.floor(Math.random()*30);let r=http.get(`http://localhost:8080/work?units=${u}&jitter_ms=15`);check(r,{"status 200":x=>x.status===200});}
