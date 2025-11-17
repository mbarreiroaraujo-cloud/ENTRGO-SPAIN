"""
NAM Immutable Log - Bitácora Inmutable con Hash Chain
Implementa registro inmutable con integridad criptográfica según especificaciones v3 GOLD
"""

import hashlib
import json
import time
import argparse
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum
import sqlite3
from pathlib import Path


class EntryType(Enum):
    """Tipos de entradas en la bitácora"""
    DECISION = "decision"
    EVALUATION = "evaluation"
    ACTION = "action"
    METRIC = "metric"
    DRIFT = "drift"
    ERROR = "error"
    CONFIG_CHANGE = "config_change"
    SYSTEM_EVENT = "system_event"


@dataclass
class LogEntry:
    """Entrada individual en la bitácora"""
    entry_id: int
    timestamp: float
    entry_type: EntryType
    data: Dict[str, Any]
    previous_hash: str
    current_hash: str
    metadata: Dict[str, Any]


class ImmutableLog:
    """
    Bitácora Inmutable con Hash Chain
    Garantiza trazabilidad completa y auditabilidad según principios NAM
    """

    def __init__(self, db_path: str = "/data/nam/immutable_log.db"):
        self.db_path = db_path
        self._ensure_database()
        self.hash_chain = []
        self._load_hash_chain()

    def _ensure_database(self):
        """Crea base de datos si no existe"""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Tabla principal de logs
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS log_entries (
                entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp REAL NOT NULL,
                entry_type TEXT NOT NULL,
                data TEXT NOT NULL,
                previous_hash TEXT NOT NULL,
                current_hash TEXT NOT NULL,
                metadata TEXT NOT NULL,
                UNIQUE(current_hash)
            )
        """)

        # Índices para búsqueda eficiente
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_timestamp
            ON log_entries(timestamp)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_entry_type
            ON log_entries(entry_type)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_current_hash
            ON log_entries(current_hash)
        """)

        # Tabla de metadatos del sistema
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS system_metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at REAL NOT NULL
            )
        """)

        conn.commit()
        conn.close()

    def _load_hash_chain(self):
        """Carga cadena de hashes desde la base de datos"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT current_hash FROM log_entries
            ORDER BY entry_id ASC
        """)

        self.hash_chain = [row[0] for row in cursor.fetchall()]
        conn.close()

    def _calculate_hash(self, entry_data: Dict[str, Any], previous_hash: str) -> str:
        """
        Calcula hash SHA-256 de la entrada
        Incluye hash anterior para crear cadena
        """
        # Serializar datos de manera determinística
        data_str = json.dumps(entry_data, sort_keys=True)

        # Combinar con hash anterior
        combined = f"{previous_hash}{data_str}"

        # Calcular hash
        hash_object = hashlib.sha256(combined.encode('utf-8'))
        return hash_object.hexdigest()

    def append(self, entry_type: EntryType, data: Dict[str, Any],
               metadata: Optional[Dict[str, Any]] = None) -> LogEntry:
        """
        Añade entrada a la bitácora inmutable
        Calcula hash y actualiza cadena
        """
        timestamp = time.time()

        # Hash anterior (genesis si es primera entrada)
        previous_hash = self.hash_chain[-1] if self.hash_chain else "genesis"

        # Preparar entrada
        entry_data = {
            "timestamp": timestamp,
            "entry_type": entry_type.value,
            "data": data,
            "metadata": metadata or {}
        }

        # Calcular hash
        current_hash = self._calculate_hash(entry_data, previous_hash)

        # Crear entrada
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        try:
            cursor.execute("""
                INSERT INTO log_entries
                (timestamp, entry_type, data, previous_hash, current_hash, metadata)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                timestamp,
                entry_type.value,
                json.dumps(data),
                previous_hash,
                current_hash,
                json.dumps(metadata or {})
            ))

            entry_id = cursor.lastrowid
            conn.commit()

            # Actualizar cadena en memoria
            self.hash_chain.append(current_hash)

            entry = LogEntry(
                entry_id=entry_id,
                timestamp=timestamp,
                entry_type=entry_type,
                data=data,
                previous_hash=previous_hash,
                current_hash=current_hash,
                metadata=metadata or {}
            )

            return entry

        except sqlite3.IntegrityError as e:
            # Hash duplicado - posible ataque o corrupción
            conn.rollback()
            raise ValueError(f"Integrity violation: duplicate hash detected") from e

        finally:
            conn.close()

    def verify_integrity(self, start_id: int = 1, end_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Verifica integridad de la cadena de hashes
        Detecta modificaciones o corrupciones
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Obtener rango de entradas
        if end_id is None:
            cursor.execute("""
                SELECT entry_id, timestamp, entry_type, data, previous_hash, current_hash, metadata
                FROM log_entries
                WHERE entry_id >= ?
                ORDER BY entry_id ASC
            """, (start_id,))
        else:
            cursor.execute("""
                SELECT entry_id, timestamp, entry_type, data, previous_hash, current_hash, metadata
                FROM log_entries
                WHERE entry_id >= ? AND entry_id <= ?
                ORDER BY entry_id ASC
            """, (start_id, end_id))

        entries = cursor.fetchall()
        conn.close()

        verification_result = {
            "valid": True,
            "entries_checked": len(entries),
            "corrupted_entries": [],
            "chain_breaks": []
        }

        expected_previous_hash = "genesis" if start_id == 1 else None

        for entry in entries:
            entry_id, timestamp, entry_type, data_json, previous_hash, current_hash, metadata_json = entry

            # Verificar encadenamiento
            if expected_previous_hash is not None and previous_hash != expected_previous_hash:
                verification_result["valid"] = False
                verification_result["chain_breaks"].append({
                    "entry_id": entry_id,
                    "expected": expected_previous_hash,
                    "found": previous_hash
                })

            # Recalcular hash
            entry_data = {
                "timestamp": timestamp,
                "entry_type": entry_type,
                "data": json.loads(data_json),
                "metadata": json.loads(metadata_json)
            }

            expected_hash = self._calculate_hash(entry_data, previous_hash)

            # Verificar hash
            if expected_hash != current_hash:
                verification_result["valid"] = False
                verification_result["corrupted_entries"].append({
                    "entry_id": entry_id,
                    "expected_hash": expected_hash,
                    "found_hash": current_hash
                })

            # Actualizar para siguiente iteración
            expected_previous_hash = current_hash

        return verification_result

    def query(self, entry_type: Optional[EntryType] = None,
              start_time: Optional[float] = None,
              end_time: Optional[float] = None,
              limit: int = 100) -> List[LogEntry]:
        """
        Consulta entradas de la bitácora
        Soporta filtrado por tipo y rango temporal
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        query = "SELECT entry_id, timestamp, entry_type, data, previous_hash, current_hash, metadata FROM log_entries WHERE 1=1"
        params = []

        if entry_type:
            query += " AND entry_type = ?"
            params.append(entry_type.value)

        if start_time:
            query += " AND timestamp >= ?"
            params.append(start_time)

        if end_time:
            query += " AND timestamp <= ?"
            params.append(end_time)

        query += " ORDER BY entry_id DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()

        entries = []
        for row in rows:
            entry_id, timestamp, entry_type_str, data_json, previous_hash, current_hash, metadata_json = row

            entry = LogEntry(
                entry_id=entry_id,
                timestamp=timestamp,
                entry_type=EntryType(entry_type_str),
                data=json.loads(data_json),
                previous_hash=previous_hash,
                current_hash=current_hash,
                metadata=json.loads(metadata_json)
            )
            entries.append(entry)

        return entries

    def get_statistics(self) -> Dict[str, Any]:
        """Obtiene estadísticas de la bitácora"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Total de entradas
        cursor.execute("SELECT COUNT(*) FROM log_entries")
        total_entries = cursor.fetchone()[0]

        # Entradas por tipo
        cursor.execute("""
            SELECT entry_type, COUNT(*)
            FROM log_entries
            GROUP BY entry_type
        """)
        entries_by_type = {row[0]: row[1] for row in cursor.fetchall()}

        # Primera y última entrada
        cursor.execute("""
            SELECT MIN(timestamp), MAX(timestamp)
            FROM log_entries
        """)
        first_ts, last_ts = cursor.fetchone()

        # Tamaño de la base de datos
        cursor.execute("SELECT page_count * page_size as size FROM pragma_page_count(), pragma_page_size()")
        db_size = cursor.fetchone()[0]

        conn.close()

        return {
            "total_entries": total_entries,
            "entries_by_type": entries_by_type,
            "first_entry_timestamp": first_ts,
            "last_entry_timestamp": last_ts,
            "database_size_bytes": db_size,
            "chain_length": len(self.hash_chain)
        }

    def export_audit_trail(self, output_path: str, start_time: Optional[float] = None,
                           end_time: Optional[float] = None):
        """Exporta audit trail para cumplimiento regulatorio"""
        entries = self.query(start_time=start_time, end_time=end_time, limit=1000000)

        audit_data = {
            "export_timestamp": time.time(),
            "start_time": start_time,
            "end_time": end_time,
            "total_entries": len(entries),
            "entries": []
        }

        for entry in entries:
            audit_data["entries"].append({
                "entry_id": entry.entry_id,
                "timestamp": entry.timestamp,
                "entry_type": entry.entry_type.value,
                "data": entry.data,
                "previous_hash": entry.previous_hash,
                "current_hash": entry.current_hash,
                "metadata": entry.metadata
            })

        with open(output_path, 'w') as f:
            json.dump(audit_data, f, indent=2)


def main():
    """CLI para la bitácora inmutable"""
    parser = argparse.ArgumentParser(description="NAM Immutable Log")
    parser.add_argument("command", choices=["append", "verify", "query", "stats", "export"])
    parser.add_argument("--entry", type=str, help="Entrada a añadir (JSON)")
    parser.add_argument("--type", type=str, help="Tipo de entrada")
    parser.add_argument("--start-id", type=int, help="ID inicial para verificación")
    parser.add_argument("--start-time", type=float, help="Timestamp inicial para consulta")
    parser.add_argument("--end-time", type=float, help="Timestamp final para consulta")
    parser.add_argument("--limit", type=int, default=100, help="Límite de resultados")
    parser.add_argument("--output", type=str, help="Archivo de salida para export")
    parser.add_argument("--db-path", type=str, default="/data/nam/immutable_log.db")

    args = parser.parse_args()

    log = ImmutableLog(db_path=args.db_path)

    if args.command == "append":
        if not args.entry or not args.type:
            print(json.dumps({"error": "Entry and type required"}))
            return

        entry_data = json.loads(args.entry)
        entry_type = EntryType(args.type)

        entry = log.append(entry_type, entry_data)

        result = {
            "entry_id": entry.entry_id,
            "timestamp": entry.timestamp,
            "current_hash": entry.current_hash
        }

        print(json.dumps(result, indent=2))

    elif args.command == "verify":
        start_id = args.start_id or 1
        result = log.verify_integrity(start_id=start_id)
        print(json.dumps(result, indent=2))

    elif args.command == "query":
        entry_type = EntryType(args.type) if args.type else None

        entries = log.query(
            entry_type=entry_type,
            start_time=args.start_time,
            end_time=args.end_time,
            limit=args.limit
        )

        result = {
            "total": len(entries),
            "entries": []
        }

        for entry in entries:
            result["entries"].append({
                "entry_id": entry.entry_id,
                "timestamp": entry.timestamp,
                "entry_type": entry.entry_type.value,
                "data": entry.data,
                "current_hash": entry.current_hash
            })

        print(json.dumps(result, indent=2))

    elif args.command == "stats":
        stats = log.get_statistics()
        print(json.dumps(stats, indent=2))

    elif args.command == "export":
        if not args.output:
            print(json.dumps({"error": "Output path required"}))
            return

        log.export_audit_trail(
            args.output,
            start_time=args.start_time,
            end_time=args.end_time
        )

        print(json.dumps({
            "status": "success",
            "output": args.output
        }))


if __name__ == "__main__":
    main()
