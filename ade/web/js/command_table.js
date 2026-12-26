// The command table as the backend lists it (`commands`), read once: which commands take a session, and which ask a
// person for a second press, with what that one does. The page keeps no list of such commands of its own.
import { sendCommand } from "./api.js";                              // the one way out

let table = null;                                                    // name → its entry; null: not read yet

/**
 * Read the table, unless it was read.
 * @returns {Promise<string>} why it could not be read, or "" once it is known
 */
export async function learn() {
  if (table) return "";                                              // it never changes while the backend runs
  const answer = await sendCommand("commands");                      // the whole table
  if (answer.ok) table = new Map(answer.result.map((entry) => [entry.name, entry]));  // by name
  return answer.ok ? "" : answer.error;                              // a failed read is tried again at the next key
}

/**
 * Whether the table was read: before that no command is run by a key, as nobody could say what it asks.
 * @returns {boolean} it was
 */
export function known() {
  return table !== null;                                             // once, for good
}

/**
 * Whether a command acts on a session it is told.
 * @param {string} name the command
 * @returns {boolean} it has a `session` argument
 */
export function takesSession(name) {
  const entry = table && table.get(name);                            // none: no such command
  return Boolean(entry) && entry.args.some((arg) => arg.type === "session");
}

/**
 * What the second press of a command does, for one that asks for it.
 * @param {string} name the command
 * @returns {string} the words after «again to»; "" when one press is enough
 */
export function secondDoes(name) {
  const entry = table && table.get(name);                            // as the table says it
  return (entry && entry.twice) || "";
}
