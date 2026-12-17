BEGIN;

CREATE TABLE IF NOT EXISTS public.suggestions (
    id serial PRIMARY KEY,
    author_name varchar(100) NOT NULL DEFAULT 'Анонимно',
    user_id integer REFERENCES public.users(id) ON DELETE SET NULL,
    category varchar(50) NOT NULL,
    title varchar(150) NOT NULL,
    content text NOT NULL,
    status varchar(30) NOT NULL DEFAULT 'На рассмотрении',
    created_at timestamp DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_suggestions_category ON public.suggestions (category);
CREATE INDEX IF NOT EXISTS idx_suggestions_status ON public.suggestions (status);
CREATE INDEX IF NOT EXISTS idx_suggestions_created_at ON public.suggestions (created_at DESC);

COMMIT;
