import {test} from 'node:test';
import assert from 'node:assert/strict';
import {redact, retrieve, contextFor} from './intelligence.js';
import {emptyState, exportBackup, importBackup} from './storage.js';
test('redacts sensitive patterns',()=>{const r=redact('email test@example.com password=example123');assert.equal(r.count,2);assert.ok(!r.text.includes('example123'));});
test('keyword retrieval',()=>assert.equal(retrieve('solar panel',[{content:'solar panel output'},{content:'unrelated'}]).length,1));
test('memory disabled and privacy enabled by default',()=>{const s=emptyState();s.memories.push({content:'favorite solar brand'});const m=contextFor('solar test@example.com',s,[]);assert.ok(!JSON.stringify(m).includes('favorite'));assert.ok(!JSON.stringify(m).includes('test@example.com'));});
test('encrypted backup rejects wrong password',async()=>{const s=emptyState();s.memories.push({content:'DEMO_PRIVATE_VALUE'});const record=await exportBackup(s,'Temporary-Password-123');assert.ok(!JSON.stringify(record).includes('DEMO_PRIVATE_VALUE'));assert.deepEqual(await importBackup(record,'Temporary-Password-123'),s);await assert.rejects(importBackup(record,'Wrong-Password-123'));});
