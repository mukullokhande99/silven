// SPDX-License-Identifier: Apache-2.0
import {run} from "./silven.mjs";
self.onmessage = event => {
  try { self.postMessage(run(event.data)); }
  catch { self.postMessage({ok:false,code:"P_INTERNAL",message:"Playground internal error; try the local compiler."}); }
};
