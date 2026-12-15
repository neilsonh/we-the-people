import { database } from "./db";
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
  officialPhoto: string | null;
};

export async function loadMembers(): Promise<Member[]> {
  const { rows } = await database().query<Row>(
    `select bioguide_id as id, full_name as name, last_name as "lastName", party, state, district, chamber,
            photo_url as photo, official_photo_url as "officialPhoto"
     from members where in_office = 1 and chamber is not null`,
  );
  return sortMembers(rows.map((row) => ({ ...row })));
}
