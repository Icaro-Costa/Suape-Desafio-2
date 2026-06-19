-- 018_storage_policies.sql
-- Políticas de acesso ao Supabase Storage (storage.objects).
-- Proteger rdo_midias no PostgreSQL não protege os arquivos no Storage —
-- as políticas abaixo garantem o controle no nível do Storage também.
--
-- Paths do bucket "documentos":
--   rdos/{rdo_id}/versoes/{versao_id}/...  → PDFs assinados  → exige pode_baixar_pdf
--   rdos/{rdo_id}/midias/...              → fotos/vídeos    → exige pode_ver_midias
--
-- Path do bucket "temp":
--   uploads/temp/{user_id}/...            → apenas o próprio usuário

CREATE POLICY storage_documentos_select ON storage.objects FOR SELECT USING (
  bucket_id = 'documentos'
  AND (
    usuario_e_admin_global()
    OR (
      split_part(name, '/', 3) = 'versoes'
      AND EXISTS (
        SELECT 1 FROM rdos r
        WHERE r.id::text = split_part(name, '/', 2)
          AND usuario_pode_na_obra(r.obra_id, 'pode_baixar_pdf')
      )
    )
    OR (
      split_part(name, '/', 3) != 'versoes'
      AND EXISTS (
        SELECT 1 FROM rdos r
        WHERE r.id::text = split_part(name, '/', 2)
          AND usuario_pode_na_obra(r.obra_id, 'pode_ver_midias')
      )
    )
  )
);

CREATE POLICY storage_temp_access ON storage.objects FOR ALL USING (
  bucket_id = 'temp'
  AND split_part(name, '/', 3) = auth.uid()::text
);

CREATE POLICY storage_midias_insert ON storage.objects FOR INSERT WITH CHECK (
  bucket_id = 'documentos'
  AND EXISTS (
    SELECT 1 FROM rdos r
    JOIN user_obra_permissao uop ON uop.obra_id = r.obra_id
    WHERE r.id::text = split_part(name, '/', 2)
      AND uop.user_id   = auth.uid()
      AND uop.role      IN ('fornecedor', 'fiscal_suape', 'fiscal_externo')
      AND uop.revoked_at IS NULL
      AND r.status      = 'rascunho'
  )
);
