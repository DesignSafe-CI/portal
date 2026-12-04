import {
  useAmendProject,
  useNotifyContext,
  usePublishProject,
  useVersionProject,
} from '@client/hooks';
import { Button, Checkbox, Input, Modal, Tag } from 'antd';
import { AxiosError } from 'axios';
import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';

export const PipelinePublishModal: React.FC<{
  projectId: string;
  entityUuids: string[];
  operation: string;
  projectType: string;
  disabled: boolean;
}> = ({ projectId, entityUuids, operation, projectType, disabled }) => {
  const [isModalOpen, setIsModalOpen] = useState(false);

  const showModal = () => {
    setIsModalOpen(true);
  };

  const handleCancel = () => {
    setIsModalOpen(false);
  };

  const [versionInfo, setVersionInfo] = useState('');

  const { mutate: publishMutation } = usePublishProject();
  const { mutate: amendMutation } = useAmendProject();
  const { mutate: versionMutation } = useVersionProject();
  const navigate = useNavigate();
  const { notifyApi } = useNotifyContext();
  const successCallback = () => {
    navigate(`/projects/${projectId}`);
    notifyApi?.open({
      type: 'success',
      message: '',
      description: 'Your publication request has been submitted',
      placement: 'bottomLeft',
    });
  };

  const errorCallback = (err: AxiosError) => {
    const desc =
      err.response?.status === 429
        ? 'This project is currently being published. Please wait and try again later.'
        : 'An unexpected error occurred while processing your publication request.';
    navigate(`/projects/${projectId}`);
    notifyApi?.open({
      type: 'error',
      message: '',
      description: desc,
      placement: 'bottomLeft',
    });
  };

  const doPublish = () => {
    switch (operation) {
      case 'publish':
        publishMutation(
          { projectId, entityUuids },
          {
            onSuccess: successCallback,
            onError: (err) => errorCallback(err as AxiosError),
          }
        );
        break;
      case 'amend':
        amendMutation(
          { projectId },
          {
            onSuccess: successCallback,
            onError: (err) => errorCallback(err as AxiosError),
          }
        );
        break;
      case 'version':
        versionMutation(
          { projectId, entityUuids, versionInfo },
          {
            onSuccess: successCallback,
            onError: (err) => errorCallback(err as AxiosError),
          }
        );
        break;
    }
  };

  const publishButtonText: Record<string, string> = {
    amend: 'Amend Publication',
    version: 'Create a New Version',
    publish: 'Request DOI & Publish',
  };

  const [publishingAgreement, setPublishingAgreement] = useState(false);

  const canPublish =
    publishingAgreement && (operation === 'version' ? !!versionInfo : true);

  return (
    <>
      <Button
        disabled={disabled}
        className="success-button"
        style={{ padding: '0px 40px' }}
        type="primary"
        onClick={showModal}
      >
        <i role="none" className="fa fa-globe"></i>&nbsp;
        {publishButtonText[operation]}
      </Button>
      <Modal
        width="60%"
        open={isModalOpen}
        footer={() => (
          <div style={{ textAlign: 'start' }}>
            <span>
              <Checkbox
                id="publication-agreement-checkbox"
                checked={publishingAgreement}
                onChange={(e) => setPublishingAgreement(e.target.checked)}
              />
              <label
                htmlFor="publication-agreement-checkbox"
                style={{ display: 'inline-flex', alignItems: 'center' }}
              >
                &nbsp;
                {['field_recon', 'other'].includes(projectType)
                  ? 'I agree to the Publishing Agreement and affirm that this dataset follows the Protected Data guidelines.'
                  : 'I agree to the Publishing Agreement'}
                &nbsp;
                <Tag
                  color="#d9534f"
                  style={{
                    borderRadius: '2.7px',
                    lineHeight: 1,
                    paddingInline: 0,
                    padding: '0.2em 0.4em 0.3em',
                    fontSize: '75%',
                  }}
                >
                  Required
                </Tag>
              </label>
            </span>
            {operation === 'version' && (
              <div style={{ textAlign: 'start', margin: '10px 0px' }}>
                {' '}
                <label
                  htmlFor="version-info-input"
                  style={{ display: 'flex', alignItems: 'center' }}
                >
                  Version Changes&nbsp;
                  <Tag
                    color="#d9534f"
                    style={{
                      borderRadius: '2.7px',
                      lineHeight: 1,
                      paddingInline: 0,
                      padding: '0.2em 0.4em 0.3em',
                      fontSize: '75%',
                    }}
                  >
                    Required
                  </Tag>
                </label>{' '}
                <div>
                  Specify what files you are adding, removing, or replacing, and
                  why these changes are needed. This will be displayed to those
                  viewing your publication, so be detailed and formal in your
                  explanation.
                </div>
                <Input.TextArea
                  autoSize={{ minRows: 3 }}
                  onChange={(e) => setVersionInfo(e.target.value)}
                  id="version-info-input"
                />
              </div>
            )}
            <div style={{ textAlign: 'end' }}>
              <Button
                disabled={!canPublish}
                onClick={doPublish}
                type="primary"
                className="success-button"
              >
                {publishButtonText[operation]}
              </Button>
            </div>
          </div>
        )}
        onCancel={handleCancel}
      >
        {['field_recon', 'other'].includes(projectType) && (
          <div className="pad-content">
            <h3>
              Guidelines Regarding the Storage and Publication of Protected Data
              in DesignSafe-CI
            </h3>
            <hr />
            <p>
              Researchers should always comply with the requirements, norms and
              procedures approved by the Institutional Review Board (IRB) or
              equivalent body, regarding human subjects’ data storage and
              publication.
            </p>
            <p>
              <i>Protected data</i> includes human subjects data with Personal
              Identifiable Information (PII), data that is protected under{' '}
              <a
                href="https://www.hhs.gov/hipaa/for-professionals/privacy/laws-regulations/index.html"
                target="_blank"
                rel="noreferrer"
                aria-describedby="msg-open-ext-site-new-window"
              >
                HIPPA
              </a>
              ,{' '}
              <a
                href="https://studentprivacy.ed.gov/faq/what-ferpa"
                target="_blank"
                rel="noreferrer"
                aria-describedby="msg-open-ext-site-new-window"
              >
                FERPA
              </a>{' '}
              and{' '}
              <a
                href="https://csrc.nist.gov/projects/risk-management/detailed-overview"
                target="_blank"
                rel="noreferrer"
                aria-describedby="msg-open-ext-site-new-window"
              >
                FISMA
              </a>{' '}
              regulations, as well as data that involves vulnerable populations
              and that contains
              <a
                href="https://en.wikipedia.org/wiki/Information_sensitivity"
                target="_blank"
                rel="noreferrer"
                aria-describedby="msg-open-ext-site-new-window"
              >
                {' '}
                sensitive information
              </a>
              .
            </p>
            <div className="overview-heading">Storing Protected Data</div>
            <p>
              DesignSafe My Data and My Projects are secure spaces to store raw
              protected data as long as it is not under HIPPA, FERPA, or FISMA
              regulations. If data needs to comply with these regulations,
              researchers must contact DesignSafe through a
              <a
                href="/help/new-ticket/"
                target="_blank"
                rel="noreferrer"
                aria-describedby="msg-open-new-window"
              >
                {' '}
                help ticket
              </a>{' '}
              to evaluate the case and use
              <a
                href="https://www.tacc.utexas.edu/protected-data-service"
                target="_blank"
                rel="noreferrer"
                aria-describedby="msg-open-ext-site-new-window"
              >
                {' '}
                TACC‘s Protected Data Service
              </a>
              . Researchers with doubts are welcome to send a{' '}
              <a
                href="/help/new-ticket/"
                target="_blank"
                aria-describedby="msg-open-new-window"
              >
                ticket
              </a>{' '}
              or join
              <a
                href="/facilities/virtual-office-hours/"
                target="_blank"
                aria-describedby="msg-open-new-window"
              >
                {' '}
                curation office hours
              </a>
              .
            </p>
            <div className="overview-heading">Publishing Protected Data</div>
            <p>
              To publish protected data researchers should adhere to the
              following procedures:
            </p>
            <p>
              1. Do not publish HIPPA, FERPA, FISMA, PII data or other sensitive
              information in DesignSafe.
            </p>
            <p>
              2. To publish protected data and any related documentation
              (reports, planning documents, field notes, etc.) it must be
              properly anonymized. No <i>direct identifiers</i> and up to three{' '}
              <i>indirect identifiers</i> are allowed. <i>Direct identifiers</i>{' '}
              include items such as participant names, participant initials,
              facial photographs (unless expressly authorized by participants),
              home addresses, social security numbers and dates of birth.{' '}
              <i>Indirect identifiers</i>
              are identifiers that, taken together, could be used to deduce
              someone’s identity. Examples of
              <i>indirect identifiers</i> include gender, household and family
              compositions, occupation, places of birth, or year of birth/age.
            </p>
            <p>
              3. If a researcher needs to restrict public access to data because
              it includes HIPPA, FERPA, PII data or other sensitive information,
              consider publishing metadata and other documentation about the
              data.
            </p>
            <p>
              4. Users of DesignSafe interested in the data will be directed to
              contact the project PI or designated point of contact through a
              published email address to request access to the data and to
              discuss the conditions for its reuse.
            </p>
            <p>
              5. Please contact DesignSafe through a{' '}
              <a
                href="/help/new-ticket/"
                target="_blank"
                aria-describedby="msg-open-new-window"
              >
                help ticket
              </a>{' '}
              or join{' '}
              <a
                href="/facilities/virtual-office-hours/"
                target="_blank"
                aria-describedby="msg-open-new-window"
              >
                curation office hours
              </a>{' '}
              prior to preparing this type of data publication.
            </p>
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
              }}
            ></div>
          </div>
        )}

        <div className="pad-content">
          <h3>Publishing Agreement</h3>
          <hr />
          <p>
            This submission represents my original work and meets the policies
            and requirements established by the DesignSafe-CI{' '}
            <a
              href="/user-guide/curating/policies/"
              target="_blank"
              aria-describedby="msg-open-new-window"
            >
              Policies
            </a>{' '}
            and{' '}
            <a
              href="user-guide/curating/bestpractices/"
              target="_blank"
              aria-describedby="msg-open-new-window"
            >
              Best Practices
            </a>
            .
          </p>
          <p>
            I grant the Data Depot Repository (DDR) all required permissions and
            licenses to make the work I publish in the DDR available for
            archiving and continued access. These permissions include allowing
            DesignSafe to:
          </p>
          <ol>
            <li>
              Disseminate the content in a variety of distribution formats
              according to the DDR{' '}
              <a
                href="/user-guide/curating/policies/"
                target="_blank"
                aria-describedby="msg-open-new-window"
              >
                Policies
              </a>{' '}
              and{' '}
              <a
                href="/user-guide/curating/bestpractices/"
                target="_blank"
                aria-describedby="msg-open-new-window"
              >
                Best Practices
              </a>
              .
            </li>
            <li>Promote and advertise the content publicly in DesignSafe.</li>
            <li>
              Store, translate, copy, or convert files to open formats to ensure
              their future preservation and accessibility.
            </li>
            <li>
              Modify the dataset interface representation for improved
              usability.
            </li>
            <li>
              Exchange and or incorporate metadata or documentation in the
              content into public access catalogues.
            </li>
            <li>
              Transfer data and metadata with respective unique digital object
              identifier (DOI) to other institution for long-term accessibility
              if needed for continued access.
            </li>
          </ol>
          <p></p>
          <p>
            I understand the type of license I choose to distribute my data, and
            I guarantee that I am entitled to grant the rights contained in
            them.
          </p>
          <p>
            I understand that after publication, my dataset might be reviewed by
            a curator who can recommend amending or versioning to comply with
            the{' '}
            <a
              href="/user-guide/curating/policies/#dataset-quality"
              target="_blank"
              aria-describedby="msg-open-new-window"
            >
              Dataset Quality Policy
            </a>
            . Failure to do so may result in the application of a{' '}
            <a
              href="/user-guide/curating/policies/#tombstone"
              target="_blank"
              aria-describedby="msg-open-new-window"
            >
              tombstone
            </a>
            .
          </p>
          <p>
            I agree that when this submission is made public with a DOI, this
            DOI will not be discarded, even when the dataset is{' '}
            <a
              href="/user-guide/curating/policies/#tombstone"
              target="_blank"
              aria-describedby="msg-open-new-window"
            >
              tombstoned
            </a>
            . If the dataset requires versioning, this will be published under
            the same DOI and former version will also be accessible on the
            landing page.
          </p>
          <p>
            I warrant that I am lawfully entitled and have full authority to
            license the content submitted, as described in this agreement. None
            of the above supersedes any prior contractual obligations with third
            parties that require any information to be kept confidential.
          </p>
          <p>
            If applicable, I warrant that I am following the IRB agreements in
            place for my research and following the{' '}
            <a
              href="/user-guide/curating/policies/#data-publication-and-usage/"
              target="_blank"
              aria-describedby="msg-open-new-window"
            >
              Protected Data Best Practices
            </a>
            .
          </p>
          <p>
            I understand that using the DDR to publish datasets is entirely
            voluntary and that I am solely responsible for all possible
            confidentiality, privacy, data quality and data content issues that
            may arise from the publication. These terms do not supersede any
            prior third party contractual obligations to confidentiality or
            proprietary information.
          </p>
        </div>
      </Modal>
    </>
  );
};
