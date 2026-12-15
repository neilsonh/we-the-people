import { openDatabase } from "./db";
import { sortMembers, type Member } from "./members";

type Row = {
  id: string;
  name: string;
  lastName: string;
  party: Member["party"];
  state: string;
  district: number | null;
  chamber: Member["chamber"];
  photo: string | null;
};

export function loadMembers(): Member[] {
  const db = openDatabase();
  try {
    const rows = db
      .prepare(
        `select bioguide_id as id, full_name as name, last_name as lastName, party, state, district, chamber,
                photo_url as photo
         from members where in_office = 1 and chamber is not null`,
      )
      .all() as Row[];
    return sortMembers(rows.map((row) => ({ ...row })));
  } finally {
    db.close();
  }
}
