"""Vector Store Manager for ChromaDB - handles database operations and semantic search."""

import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple

import chromadb
from chromadb.utils import embedding_functions

logger = logging.getLogger(__name__)


class VectorStoreManager:
    """
    Manages ChromaDB vector store operations for game data.

    Handles creation, persistence, and querying of vector embeddings.
    """

    def __init__(
        self,
        db_path: str = "chromadb",
        collection_name: str = "udaplay",
        embedding_model: str = "default"
    ):
        """
        Initialize vector store manager.

        Args:
            db_path: Path to ChromaDB persistent storage
            collection_name: Name of the collection
            embedding_model: Embedding model to use
        """
        self.db_path = db_path
        self.collection_name = collection_name

        # Create persistent client
        self.client = chromadb.PersistentClient(path=db_path)

        # Set up embedding function
        self.embedding_fn = embedding_functions.DefaultEmbeddingFunction()

        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            embedding_function=self.embedding_fn,
            metadata={"hnsw:space": "cosine"}
        )

        logger.info(f"Vector store initialized: {db_path}/{collection_name}")

    def add_games(self, games: List[Dict[str, Any]]) -> int:
        """
        Add games to the vector store.

        Args:
            games: List of game dictionaries

        Returns:
            Number of games added
        """
        if not games:
            logger.warning("No games provided to add")
            return 0

        documents = []
        ids = []
        metadatas = []

        for game in games:
            game_id = str(game.get("id", ""))
            if not game_id:
                logger.warning(f"Game missing id: {game}")
                continue

            # Create document text combining all fields
            doc_text = self._create_document_text(game)

            # Prepare metadata (store as strings for ChromaDB)
            # Support both old and new field name formats
            title = game.get("title") or game.get("Name", "")
            release = game.get("release_date") or game.get("YearOfRelease", "")
            developer = game.get("developer", "")
            publisher = game.get("publisher") or game.get("Publisher", "")
            platforms = game.get("platform") or game.get("Platform", [])
            genres = game.get("genre") or game.get("Genre", [])
            rating = game.get("rating", "")

            metadata = {
                "title": title,
                "release_date": release,
                "developer": developer,
                "publisher": publisher,
                "platforms": json.dumps(platforms) if isinstance(platforms, list) else platforms,
                "genres": json.dumps(genres) if isinstance(genres, list) else genres,
                "rating": str(rating),
            }

            documents.append(doc_text)
            ids.append(game_id)
            metadatas.append(metadata)

        if documents:
            self.collection.add(
                documents=documents,
                ids=ids,
                metadatas=metadatas
            )
            logger.info(f"Added {len(documents)} games to vector store")
            return len(documents)

        return 0

    def search(
        self,
        query: str,
        top_k: int = 5
    ) -> List[Tuple[str, float, Dict[str, Any]]]:
        """
        Search for games using semantic similarity.

        Args:
            query: Search query
            top_k: Number of results to return

        Returns:
            List of (title, distance, metadata) tuples
        """
        try:
            results = self.collection.query(
                query_texts=[query],
                n_results=top_k
            )

            # Format results
            formatted_results = []
            if results and results["documents"] and len(results["documents"]) > 0:
                docs = results["documents"][0]
                distances = results["distances"][0] if results.get("distances") else [0] * len(docs)
                metadatas = results["metadatas"][0] if results.get("metadatas") else [{}] * len(docs)

                for doc, distance, metadata in zip(docs, distances, metadatas):
                    # Convert distance to similarity score (cosine similarity)
                    similarity = 1 - distance
                    formatted_results.append((doc, similarity, metadata))

            logger.info(f"Search for '{query}' returned {len(formatted_results)} results")
            return formatted_results

        except Exception as e:
            logger.error(f"Search error: {e}")
            return []

    def get_collection_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the collection.

        Returns:
            Dictionary with collection statistics
        """
        try:
            count = self.collection.count()
            return {
                "collection_name": self.collection_name,
                "total_documents": count,
                "db_path": self.db_path
            }
        except Exception as e:
            logger.error(f"Error getting collection stats: {e}")
            return {}

    def clear_collection(self) -> None:
        """Clear all documents from the collection."""
        try:
            count = self.collection.count()
            if count > 0:
                # Get all ids and delete them
                ids = self.collection.get()["ids"]
                self.collection.delete(ids=ids)
                logger.info(f"Cleared {count} documents from collection")
        except Exception as e:
            logger.error(f"Error clearing collection: {e}")

    @staticmethod
    def _create_document_text(game: Dict[str, Any]) -> str:
        """
        Create a text document from game data for embedding.
        Handles both old format (title, developer, etc.) and new format (Name, YearOfRelease, etc.).

        Args:
            game: Game dictionary

        Returns:
            Formatted document text
        """
        # Support both field name formats
        name = game.get('title') or game.get('Name', '')
        year = game.get('release_date') or game.get('YearOfRelease', '')
        platforms = game.get('platform') or game.get('Platform', [])
        genres = game.get('genre') or game.get('Genre', [])
        publisher = game.get('publisher') or game.get('Publisher', '')
        description = game.get('description') or game.get('Description', '')
        developer = game.get('developer', '')
        rating = game.get('rating', '')

        # Ensure platforms and genres are lists
        if isinstance(platforms, str):
            platforms = [platforms]
        if isinstance(genres, str):
            genres = [genres]

        parts = [
            f"Title: {name}",
            f"Release Date: {year}",
        ]

        if platforms:
            parts.append(f"Platforms: {', '.join(platforms)}")
        if genres:
            parts.append(f"Genres: {', '.join(genres)}")
        if publisher:
            parts.append(f"Publisher: {publisher}")
        if developer:
            parts.append(f"Developer: {developer}")
        if rating:
            parts.append(f"Rating: {rating}")
        if description:
            parts.append(f"Description: {description}")

        return "\n".join(parts)

    @staticmethod
    def load_games_from_json(filepath: str) -> List[Dict[str, Any]]:
        """
        Load games from JSON file.

        Args:
            filepath: Path to JSON file

        Returns:
            List of game dictionaries
        """
        try:
            path = Path(filepath)
            if not path.exists():
                logger.error(f"File not found: {filepath}")
                return []

            with open(path, "r") as f:
                games = json.load(f)

            logger.info(f"Loaded {len(games)} games from {filepath}")
            return games

        except Exception as e:
            logger.error(f"Error loading games: {e}")
            return []

    @staticmethod
    def load_games_from_folder(folder_path: str = "games") -> List[Dict[str, Any]]:
        """
        Load games from individual JSON files in a folder.

        Args:
            folder_path: Path to folder containing individual game JSON files

        Returns:
            List of game dictionaries with id field added
        """
        try:
            folder = Path(folder_path)
            if not folder.exists():
                logger.error(f"Folder not found: {folder_path}")
                return []

            games = []
            json_files = sorted(folder.glob("*.json"))

            for idx, json_file in enumerate(json_files, 1):
                try:
                    with open(json_file, "r") as f:
                        game_data = json.load(f)
                        # Add id if not present
                        if "id" not in game_data:
                            game_data["id"] = idx
                        games.append(game_data)
                except Exception as e:
                    logger.warning(f"Error loading {json_file}: {e}")
                    continue

            logger.info(f"Loaded {len(games)} games from {folder_path}")
            return games

        except Exception as e:
            logger.error(f"Error loading games from folder: {e}")
            return []
