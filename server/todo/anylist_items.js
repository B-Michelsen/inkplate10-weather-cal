// Writes the unchecked item names of the AnyList list named by argv[2] as a
// JSON array to the file named by argv[3]. Credentials come from ANYLIST_EMAIL
// and ANYLIST_PASSWORD.
const fs = require('fs');

const AnyList = require('anylist');

async function main() {
  const listName = process.argv[2];
  const any = new AnyList({
    email: process.env.ANYLIST_EMAIL,
    password: process.env.ANYLIST_PASSWORD,
  });
  try {
    await any.login(false);
    await any.getLists();
    const list = any.getListByName(listName);
    if (!list) throw new Error(`no list named "${listName}"`);
    const names = list.items.filter((item) => !item.checked).map((item) => item.name);
    fs.writeFileSync(process.argv[3], JSON.stringify(names));
  } finally {
    any.teardown();
  }
}

main().catch((err) => {
  console.error(err.message || err);
  process.exit(1);
});
