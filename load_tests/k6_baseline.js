import http from "k6/http"; import {check} from "k6";
export const options={scenarios:{baseline:{executor:"ramping-arrival-rate",startRate:2,timeUnit:"1s",preAllocatedVUs:20,maxVUs:150,stages:[{duration:"60s",target:5},{duration:"120s",target:10},{duration:"60s",target:20},{duration:"120s",target:5},{duration:"60s",target:0}]}},thresholds:{http_req_failed:["rate<0.05"]}};
export default function(){let u=15+Math.floor(Math.random()*20);let r=http.get(`http://localhost:8080/work?units=${u}&jitter_ms=10`);check(r,{"status 200":x=>x.status===200});}
