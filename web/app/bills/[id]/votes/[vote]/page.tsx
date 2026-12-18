import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { StateVoteView } from "@/components/state-vote";
import { loadStateVote } from "@/lib/load-state-bills";
import { stateBillId, stateVoteId } from "@/lib/state-bills";

export const dynamic = "force-dynamic";

type Params = Promise<{ id: string; vote: string }>;

async function find(params: Params) {
  const { id, vote } = await params;
  const [billId, voteId] = [stateBillId(id), stateVoteId(vote)];
  return billId && voteId ? loadStateVote(billId, voteId) : null;
}

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const vote = await find(params);
  return { title: vote ? `${vote.bill.identifier} · Vote` : "Not found" };
}

export default async function StateVotePage({ params }: { params: Params }) {
  const vote = await find(params);
  if (!vote) notFound();
  return <StateVoteView vote={vote} />;
}
