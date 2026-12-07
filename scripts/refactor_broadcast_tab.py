import re

with open('frontend/src/components/BroadcastGroupsTab.tsx', 'r', encoding='utf-8') as f:
    text = f.read()

# 1. Add import
import_stmt = """import {
  CreateGroupModal,
  InviteQrModal,
  PushDocsModal,
  PullTaskModal,
  HtmlDesignModal,
} from './broadcast';
"""

idx_import = text.find("from '../types';")
if idx_import != -1:
    line_end = text.find('\n', idx_import) + 1
    text = text[:line_end] + import_stmt + text[line_end:]

# 2. Replace the 5 modals (lines 1412 to 2779)
marker_start = '{/* Modal: Crear Nuevo Grupo de Difusión en WhatsApp */}'
marker_end = '    </div>\n  );\n};'

idx_start = text.find(marker_start)
idx_end = text.rfind(marker_end)

if idx_start == -1 or idx_end == -1:
    print('ERROR: markers not found!', idx_start, idx_end)
    exit(1)

modals_replacement = """{/* Modales Modulares B2B */}
      <CreateGroupModal
        isOpen={createOpen}
        onClose={() => setCreateOpen(false)}
        connectedInstances={connectedInstances}
        groupForm={groupForm}
        setGroupForm={setGroupForm}
        creatingGroup={creatingGroup}
        onSubmit={handleCreateGroup}
      />

      <InviteQrModal
        group={selectedQrGroup}
        copiedKey={copiedKey}
        emailInput={emailInput}
        setEmailInput={setEmailInput}
        sendingEmail={sendingEmail}
        onClose={() => setSelectedQrGroup(null)}
        onCopy={copyToClipboard}
        onSendInviteEmails={handleSendInviteEmails}
      />

      <PushDocsModal
        selectedApiGroup={selectedApiGroup}
        onClose={() => setSelectedApiGroup(null)}
        copiedKey={copiedKey}
        copyToClipboard={copyToClipboard}
      />

      <PullTaskModal
        selectedPullGroup={selectedPullGroup}
        editingPullTask={editingPullTask}
        templates={templates}
        pullForm={pullForm}
        setPullForm={setPullForm}
        pullTestLoading={pullTestLoading}
        pullTestResult={pullTestResult}
        savingPullTask={savingPullTask}
        onClose={() => {
          setSelectedPullGroup(null);
          setEditingPullTask(null);
        }}
        onTestEndpoint={handleTestPullEndpoint}
        onSave={handleSavePullTask}
      />

      <HtmlDesignModal
        isOpen={showDesignModal}
        onClose={() => setShowDesignModal(false)}
        designForm={designForm}
        setDesignForm={setDesignForm}
        designSaving={designSaving}
        designPreviewLoading={designPreviewLoading}
        designPreviewResult={designPreviewResult}
        onPreview={handlePreviewDesignTemplate}
        onSave={handleSaveDesignTemplate}
      />
"""

new_text = text[:idx_start] + modals_replacement + text[idx_end:]

with open('frontend/src/components/BroadcastGroupsTab.tsx', 'w', encoding='utf-8') as f:
    f.write(new_text)

print('Successfully updated BroadcastGroupsTab.tsx!')
