export type Severity = 'Critical' | 'High' | 'Medium' | 'Low' | 'Informational';
export interface Finding { id:string; title:string; category:string; description:string; evidence:string; severity:Severity; why:string; remediation:string; confidence:string }
export interface Scan { id:string; target:string; score:number; status:string; createdAt:string; findings:Finding[]; assessmentType:'public'|'local-fixture'|'local-test-target' }
