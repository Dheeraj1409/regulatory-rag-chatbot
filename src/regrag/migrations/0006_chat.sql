-- The chat page (Topic 13): conversations, their turns, and feedback on the answers.

-- The id is the conversation's only key: a random uuid the page keeps, so it is never shown to
-- the gateway (that gets a hash of it).
CREATE TABLE conversations (
    id uuid PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- One question and its answer. The earlier questions of the conversation are the history the
-- rewriter reads (Topic 8).
CREATE TABLE turns (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    conversation_id uuid NOT NULL REFERENCES conversations ON DELETE CASCADE,
    question text NOT NULL,
    query text NOT NULL,  -- what was searched and answered: the rewrite, when there is one
    status text NOT NULL CHECK (status IN ('answered', 'refused', 'failed')),
    confidence text CHECK (confidence IN ('High', 'Medium', 'Low')),
    answer jsonb NOT NULL,  -- the whole answer record (answer.Answer), errors included
    index_name text NOT NULL,
    reranker text,
    prompt_version text NOT NULL,
    seconds real NOT NULL,  -- the whole turn, as the server measured it
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX turns_conversation ON turns (conversation_id, id);

-- Thumbs up or down and an optional comment, one per turn: a second click replaces the first.
CREATE TABLE feedback (
    turn_id bigint PRIMARY KEY REFERENCES turns ON DELETE CASCADE,
    rating smallint NOT NULL CHECK (rating IN (-1, 1)),
    comment text CHECK (length(comment) <= 2000),
    -- written out as a test set draft (`regrag feedback --drafts`): a person then writes the
    -- correct answer and evidence and moves it into evals/testset.yaml
    drafted_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX feedback_down ON feedback (created_at) WHERE rating = -1;
