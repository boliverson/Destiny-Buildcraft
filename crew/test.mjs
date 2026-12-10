import assert from 'node:assert/strict';
import {builds,filter,roll,fromHash} from './dist/presets.mjs';
assert.equal(builds.length,12);
assert.equal(new Set(builds.map(x=>x.id)).size,12);
for(const cls of ['Hunter','Titan','Warlock'])
 for(const mode of ['PvE','PvP'])
  assert.ok(filter(cls,mode).every(b=>b.cls===cls&&b.mode===mode)&&filter(cls,mode).length);
assert.ok(roll(builds,builds[0].id,()=>0).id!==builds[0].id);
assert.equal(roll([builds[0]],builds[0].id),builds[0]);
assert.equal(roll([]),null);
for(const row of builds){assert.equal(row.weapons.length,3);assert.equal(fromHash('#roll='+row.id),row)}
assert.equal(fromHash('#roll=<script>'),null);
console.log('12 generic presets, class/mode intersection, no immediate repeats, and exact share links passed.');
