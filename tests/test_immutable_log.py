"""
Tests unitarios para la Bitácora Inmutable
"""

import pytest
import os
import tempfile
import json
import time
from src.nam.log.immutable_log import (
    ImmutableLog,
    LogEntry,
    EntryType
)


class TestImmutableLog:
    """Tests para la Bitácora Inmutable"""

    @pytest.fixture
    def temp_db(self):
        """Fixture para crear base de datos temporal"""
        fd, path = tempfile.mkstemp(suffix='.db')
        os.close(fd)
        yield path
        # Cleanup
        if os.path.exists(path):
            os.unlink(path)

    def test_initialization_creates_database(self, temp_db):
        """Test que la inicialización crea la base de datos"""
        log = ImmutableLog(db_path=temp_db)

        assert os.path.exists(temp_db)
        assert len(log.hash_chain) == 0

    def test_append_first_entry_uses_genesis_hash(self, temp_db):
        """Test que la primera entrada usa hash 'genesis'"""
        log = ImmutableLog(db_path=temp_db)

        entry = log.append(
            entry_type=EntryType.DECISION,
            data={"action": "scale_up", "confidence": 0.85}
        )

        assert entry.previous_hash == "genesis"
        assert entry.current_hash != "genesis"
        assert len(log.hash_chain) == 1

    def test_append_creates_valid_entry(self, temp_db):
        """Test que append crea entrada válida"""
        log = ImmutableLog(db_path=temp_db)

        data = {"action": "scale_up", "confidence": 0.85}
        metadata = {"user": "system", "version": "1.0"}

        entry = log.append(
            entry_type=EntryType.DECISION,
            data=data,
            metadata=metadata
        )

        assert isinstance(entry, LogEntry)
        assert entry.entry_type == EntryType.DECISION
        assert entry.data == data
        assert entry.metadata == metadata
        assert entry.entry_id > 0
        assert entry.timestamp > 0

    def test_append_chains_hashes_correctly(self, temp_db):
        """Test que las entradas se encadenan correctamente"""
        log = ImmutableLog(db_path=temp_db)

        # Primera entrada
        entry1 = log.append(
            entry_type=EntryType.DECISION,
            data={"step": 1}
        )

        # Segunda entrada
        entry2 = log.append(
            entry_type=EntryType.DECISION,
            data={"step": 2}
        )

        # El hash anterior de entry2 debe ser el hash actual de entry1
        assert entry2.previous_hash == entry1.current_hash

        # La cadena debe tener 2 hashes
        assert len(log.hash_chain) == 2

    def test_multiple_appends_maintain_chain(self, temp_db):
        """Test que múltiples appends mantienen la cadena"""
        log = ImmutableLog(db_path=temp_db)

        entries = []
        for i in range(10):
            entry = log.append(
                entry_type=EntryType.METRIC,
                data={"value": i}
            )
            entries.append(entry)

        # Verificar que todos están encadenados
        for i in range(1, len(entries)):
            assert entries[i].previous_hash == entries[i-1].current_hash

        # La cadena debe tener 10 hashes
        assert len(log.hash_chain) == 10

    def test_verify_integrity_on_valid_chain(self, temp_db):
        """Test que verify_integrity aprueba cadena válida"""
        log = ImmutableLog(db_path=temp_db)

        # Crear varias entradas
        for i in range(5):
            log.append(
                entry_type=EntryType.DECISION,
                data={"step": i}
            )

        # Verificar integridad
        result = log.verify_integrity()

        assert result["valid"] == True
        assert result["entries_checked"] == 5
        assert len(result["corrupted_entries"]) == 0
        assert len(result["chain_breaks"]) == 0

    def test_verify_integrity_detects_tampering(self, temp_db):
        """Test que verify_integrity detecta modificaciones"""
        log = ImmutableLog(db_path=temp_db)

        # Crear entradas
        for i in range(3):
            log.append(
                entry_type=EntryType.DECISION,
                data={"step": i}
            )

        # Corromper manualmente la base de datos
        import sqlite3
        conn = sqlite3.connect(temp_db)
        cursor = conn.cursor()

        # Modificar el hash de una entrada (simular tampering)
        cursor.execute("""
            UPDATE log_entries
            SET current_hash = 'tampered_hash'
            WHERE entry_id = 2
        """)
        conn.commit()
        conn.close()

        # Recargar log
        log2 = ImmutableLog(db_path=temp_db)

        # Verificar integridad
        result = log2.verify_integrity()

        # Debería detectar la corrupción
        assert result["valid"] == False
        assert len(result["corrupted_entries"]) > 0

    def test_query_returns_entries(self, temp_db):
        """Test que query retorna entradas"""
        log = ImmutableLog(db_path=temp_db)

        # Crear entradas de diferentes tipos
        log.append(EntryType.DECISION, {"action": "scale_up"})
        log.append(EntryType.METRIC, {"latency": 100})
        log.append(EntryType.DECISION, {"action": "scale_down"})

        # Query todas las entradas
        entries = log.query(limit=100)

        assert len(entries) == 3

    def test_query_filters_by_type(self, temp_db):
        """Test que query filtra por tipo"""
        log = ImmutableLog(db_path=temp_db)

        # Crear entradas de diferentes tipos
        log.append(EntryType.DECISION, {"action": "scale_up"})
        log.append(EntryType.METRIC, {"latency": 100})
        log.append(EntryType.DECISION, {"action": "scale_down"})
        log.append(EntryType.DRIFT, {"detected": True})

        # Query solo DECISION
        decisions = log.query(entry_type=EntryType.DECISION, limit=100)

        assert len(decisions) == 2
        assert all(e.entry_type == EntryType.DECISION for e in decisions)

    def test_query_filters_by_time_range(self, temp_db):
        """Test que query filtra por rango temporal"""
        log = ImmutableLog(db_path=temp_db)

        # Crear entradas con timestamps diferentes
        start_time = time.time()

        log.append(EntryType.DECISION, {"step": 1})
        time.sleep(0.01)

        middle_time = time.time()

        log.append(EntryType.DECISION, {"step": 2})
        time.sleep(0.01)

        end_time = time.time()

        # Query en rango específico
        entries = log.query(
            start_time=middle_time - 0.1,
            end_time=middle_time + 0.1,
            limit=100
        )

        # Debería retornar solo la entrada del medio
        assert len(entries) >= 1

    def test_query_respects_limit(self, temp_db):
        """Test que query respeta el límite"""
        log = ImmutableLog(db_path=temp_db)

        # Crear muchas entradas
        for i in range(20):
            log.append(EntryType.METRIC, {"value": i})

        # Query con límite
        entries = log.query(limit=5)

        assert len(entries) == 5

    def test_get_statistics(self, temp_db):
        """Test que get_statistics retorna info correcta"""
        log = ImmutableLog(db_path=temp_db)

        # Crear entradas de varios tipos
        log.append(EntryType.DECISION, {"step": 1})
        log.append(EntryType.DECISION, {"step": 2})
        log.append(EntryType.METRIC, {"latency": 100})
        log.append(EntryType.DRIFT, {"detected": True})

        stats = log.get_statistics()

        assert stats["total_entries"] == 4
        assert "decision" in stats["entries_by_type"]
        assert stats["entries_by_type"]["decision"] == 2
        assert stats["entries_by_type"]["metric"] == 1
        assert stats["chain_length"] == 4
        assert stats["first_entry_timestamp"] is not None
        assert stats["last_entry_timestamp"] is not None

    def test_export_audit_trail(self, temp_db):
        """Test que export_audit_trail crea archivo válido"""
        log = ImmutableLog(db_path=temp_db)

        # Crear entradas
        for i in range(5):
            log.append(
                EntryType.DECISION,
                data={"action": f"action_{i}"}
            )

        # Exportar
        fd, export_path = tempfile.mkstemp(suffix='.json')
        os.close(fd)

        try:
            log.export_audit_trail(export_path)

            # Verificar que el archivo existe
            assert os.path.exists(export_path)

            # Cargar y verificar contenido
            with open(export_path, 'r') as f:
                audit_data = json.load(f)

            assert "export_timestamp" in audit_data
            assert "total_entries" in audit_data
            assert audit_data["total_entries"] == 5
            assert len(audit_data["entries"]) == 5

            # Verificar estructura de entradas
            for entry in audit_data["entries"]:
                assert "entry_id" in entry
                assert "timestamp" in entry
                assert "entry_type" in entry
                assert "data" in entry
                assert "previous_hash" in entry
                assert "current_hash" in entry

        finally:
            if os.path.exists(export_path):
                os.unlink(export_path)

    def test_load_hash_chain_on_initialization(self, temp_db):
        """Test que carga hash chain existente al inicializar"""
        # Crear log y añadir entradas
        log1 = ImmutableLog(db_path=temp_db)

        for i in range(3):
            log1.append(EntryType.DECISION, {"step": i})

        chain_length1 = len(log1.hash_chain)

        # Crear nueva instancia del mismo DB
        log2 = ImmutableLog(db_path=temp_db)

        # Debería haber cargado la cadena existente
        assert len(log2.hash_chain) == chain_length1

    def test_different_entry_types(self, temp_db):
        """Test que maneja todos los tipos de entradas"""
        log = ImmutableLog(db_path=temp_db)

        # Probar todos los tipos
        entry_types = [
            EntryType.DECISION,
            EntryType.EVALUATION,
            EntryType.ACTION,
            EntryType.METRIC,
            EntryType.DRIFT,
            EntryType.ERROR,
            EntryType.CONFIG_CHANGE,
            EntryType.SYSTEM_EVENT
        ]

        for entry_type in entry_types:
            entry = log.append(
                entry_type=entry_type,
                data={"type": entry_type.value}
            )
            assert entry.entry_type == entry_type

    def test_hash_calculation_is_deterministic(self, temp_db):
        """Test que el cálculo de hash es determinístico"""
        log = ImmutableLog(db_path=temp_db)

        data = {"action": "scale_up", "confidence": 0.85}
        previous_hash = "test_hash"

        # Calcular hash dos veces con mismos datos
        hash1 = log._calculate_hash(data, previous_hash)
        hash2 = log._calculate_hash(data, previous_hash)

        assert hash1 == hash2

    def test_hash_changes_with_different_data(self, temp_db):
        """Test que el hash cambia con datos diferentes"""
        log = ImmutableLog(db_path=temp_db)

        previous_hash = "test_hash"

        hash1 = log._calculate_hash({"value": 1}, previous_hash)
        hash2 = log._calculate_hash({"value": 2}, previous_hash)

        assert hash1 != hash2

    def test_hash_changes_with_different_previous_hash(self, temp_db):
        """Test que el hash cambia con previous_hash diferente"""
        log = ImmutableLog(db_path=temp_db)

        data = {"action": "test"}

        hash1 = log._calculate_hash(data, "hash_1")
        hash2 = log._calculate_hash(data, "hash_2")

        assert hash1 != hash2

    def test_concurrent_appends_maintain_integrity(self, temp_db):
        """Test que appends concurrentes mantienen integridad"""
        log = ImmutableLog(db_path=temp_db)

        # Simular appends rápidos
        entries = []
        for i in range(100):
            entry = log.append(
                EntryType.METRIC,
                data={"iteration": i}
            )
            entries.append(entry)

        # Verificar que todos están correctamente encadenados
        for i in range(1, len(entries)):
            assert entries[i].previous_hash == entries[i-1].current_hash

        # Verificar integridad completa
        result = log.verify_integrity()
        assert result["valid"] == True


class TestLogEntry:
    """Tests para LogEntry"""

    def test_log_entry_creation(self):
        """Test de creación de LogEntry"""
        entry = LogEntry(
            entry_id=1,
            timestamp=123456789.0,
            entry_type=EntryType.DECISION,
            data={"action": "scale_up"},
            previous_hash="prev_hash",
            current_hash="curr_hash",
            metadata={"user": "system"}
        )

        assert entry.entry_id == 1
        assert entry.timestamp == 123456789.0
        assert entry.entry_type == EntryType.DECISION
        assert entry.data["action"] == "scale_up"
        assert entry.previous_hash == "prev_hash"
        assert entry.current_hash == "curr_hash"
        assert entry.metadata["user"] == "system"


class TestEntryType:
    """Tests para EntryType enum"""

    def test_all_entry_types_defined(self):
        """Test que todos los tipos de entrada están definidos"""
        types = [
            EntryType.DECISION,
            EntryType.EVALUATION,
            EntryType.ACTION,
            EntryType.METRIC,
            EntryType.DRIFT,
            EntryType.ERROR,
            EntryType.CONFIG_CHANGE,
            EntryType.SYSTEM_EVENT
        ]

        assert len(types) == 8

    def test_entry_type_values(self):
        """Test que los valores de EntryType son correctos"""
        assert EntryType.DECISION.value == "decision"
        assert EntryType.METRIC.value == "metric"
        assert EntryType.DRIFT.value == "drift"


class TestIntegrationImmutableLog:
    """Tests de integración para bitácora inmutable"""

    def test_full_logging_lifecycle(self):
        """Test del ciclo de vida completo de logging"""
        fd, db_path = tempfile.mkstemp(suffix='.db')
        os.close(fd)

        try:
            log = ImmutableLog(db_path=db_path)

            # 1. Registrar decisión
            decision_entry = log.append(
                EntryType.DECISION,
                data={
                    "action": "scale_up",
                    "confidence": 0.85,
                    "reason": "high_latency"
                }
            )

            # 2. Registrar acción
            action_entry = log.append(
                EntryType.ACTION,
                data={
                    "action_id": decision_entry.entry_id,
                    "status": "executing"
                }
            )

            # 3. Registrar métricas post-acción
            metric_entry = log.append(
                EntryType.METRIC,
                data={
                    "latency_p95": 150,
                    "throughput": 1200
                }
            )

            # 4. Verificar integridad
            verification = log.verify_integrity()
            assert verification["valid"] == True

            # 5. Consultar historial
            history = log.query(limit=10)
            assert len(history) == 3

            # 6. Exportar audit trail
            fd2, export_path = tempfile.mkstemp(suffix='.json')
            os.close(fd2)

            try:
                log.export_audit_trail(export_path)

                with open(export_path, 'r') as f:
                    audit = json.load(f)

                assert audit["total_entries"] == 3

            finally:
                if os.path.exists(export_path):
                    os.unlink(export_path)

        finally:
            if os.path.exists(db_path):
                os.unlink(db_path)

    def test_persistence_across_instances(self):
        """Test que los datos persisten entre instancias"""
        fd, db_path = tempfile.mkstemp(suffix='.db')
        os.close(fd)

        try:
            # Primera instancia - escribir datos
            log1 = ImmutableLog(db_path=db_path)

            for i in range(5):
                log1.append(EntryType.METRIC, {"value": i})

            stats1 = log1.get_statistics()

            # Segunda instancia - leer datos
            log2 = ImmutableLog(db_path=db_path)

            stats2 = log2.get_statistics()

            # Los datos deberían ser los mismos
            assert stats2["total_entries"] == stats1["total_entries"]
            assert len(log2.hash_chain) == len(log1.hash_chain)

            # Agregar más datos con segunda instancia
            log2.append(EntryType.DECISION, {"action": "test"})

            # Tercera instancia - verificar todo
            log3 = ImmutableLog(db_path=db_path)

            stats3 = log3.get_statistics()
            assert stats3["total_entries"] == 6

            # Verificar integridad completa
            verification = log3.verify_integrity()
            assert verification["valid"] == True

        finally:
            if os.path.exists(db_path):
                os.unlink(db_path)


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
