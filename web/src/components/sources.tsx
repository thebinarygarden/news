import { useState } from 'react';
import { IconX } from '@binarygarden/flora/icons';
import { Tag } from '@binarygarden/flora/ui';
import type { Article } from '../../shared/files.ts';

/**
 * A story's sources: every publisher once, as a pill. Picking one lists the
 * titles of its articles, each a link to the article; picking it again, or
 * another, closes it.
 */
export function Sources({
  articles,
}: {
  /** the articles the story cites, in the order it cites them */
  articles: Article[];
}) {
  const [picked, pick] = useState<string | null>(null);
  const byPublisher = new Map<string, Article[]>();
  for (const article of articles) {
    byPublisher.set(article.publisher, [
      ...(byPublisher.get(article.publisher) ?? []),
      article,
    ]);
  }
  return (
    <div className="news-sources">
      <div className="news-sources-publishers">
        {[...byPublisher.keys()].map((publisher) => (
          <Tag
            key={publisher}
            selected={publisher === picked}
            onClick={() => pick(publisher === picked ? null : publisher)}
          >
            {publisher}
            {publisher === picked && <IconX size={12} />}
          </Tag>
        ))}
      </div>
      {picked && (
        <ul>
          {(byPublisher.get(picked) ?? []).map((article) => (
            <li key={article.id}>
              <a href={article.url} target="_blank" rel="noopener noreferrer">
                {article.title}
              </a>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
